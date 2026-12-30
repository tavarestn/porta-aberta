"""Versão global em inglês: só entra o que o robô consegue confirmar na página oficial.

Dois caminhos:
1. data/global.json, escrita à mão. Cada item traz trechos ("evidence") que precisam continuar na página oficial.
2. Achados do robô: o link oficial que aparece no post de uma fonte em inglês só entra se a página oficial
   disser o mesmo prazo e falar de dinheiro (bolsa, prêmio, viagem paga).
Item que não é confirmado há mais de DIAS dias some do site; se a página abriu e o trecho sumiu, some na hora.
"""
from __future__ import annotations

import json
import re
from collections.abc import Callable
from datetime import date
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from . import base, feeds, paginas, prazos, regras
from .prazos import normal

DIAS = 7
MAX_PAGINAS = 90
_MES = "January February March April May June July August September October November December".split()

SOCIAL = re.compile(
    r"facebook|twitter|//(?:www\.)?x\.com|linkedin|whatsapp|telegram|//t\.me|instagram|youtu|pinterest|google\.|bit\.ly|reddit|wp\.me|wordpress|gravatar|"
    r"tiktok|threads\.|addtoany|apple\.com|airtable|smapply|typeform|jotform|tfaforms|forms?\.(?:gle|office)|formstack|submittable|zoom\.us|luma\.com|\.pdf(?:$|\?)|cookie|privacy|/feed", re.I)
DINHEIRO = {
    "full funding": r"fully[- ]funded|full scholarship|all expenses|full funding",
    "stipend": r"\bstipend|monthly allowance|living allowance|\bsalary\b",
    "tuition": r"(?:covers?|full|free|waive\w*)[^.]{0,40}tuition|tuition (?:waiver|fee (?:waiver|reduction))",
    "travel": r"travel (?:grant|costs?|expenses|support|allowance|funding)|airfare|flights?\b[^.]{0,30}(?:covered|paid|included)",
    "accommodation": r"accommodation|housing|lodging",
    "prize money": r"cash prize|prize money|(?:[$€£]|usd|eur) ?\d[\d.,]*k? (?:cash |usd |in )?(?:prize|award)|prizes? of (?:[$€£]|usd|eur)|(?:[$€£]) ?\d[\d.,]*k? prize",
    "grant": r"grants? (?:of|up to|worth|between)|(?:award|funding|receive)[^.]{0,40}(?:[$€£]|usd|eur) ?\d",
}
_RD = {k: re.compile(v) for k, v in DINHEIRO.items()}
TIPO_EN = {"bolsa": "scholarship", "exterior": "scholarship", "premio": "prize", "projeto": "project", "evento": "travel", "estagio": "internship"}


def aperta(t: str) -> str:
    """Só letras, números e moeda: assim quebra de linha, tag no meio da data e tipo de aspas não atrapalham."""
    return re.sub(r"[^a-z0-9$€£]+", "", normal(t.replace("&nbsp;", " ")))


def tem_tudo(pagina: str, trechos: list[str]) -> bool:
    p = aperta(pagina)
    return bool(trechos) and all(aperta(t) in p for t in trechos)


def tem_data(pagina: str, d: date) -> bool:
    p, m = aperta(pagina), _MES[d.month - 1].lower()
    dia, nomes = str(d.day), {m, m[:3]} | ({"sept"} if d.month == 9 else set())
    formas = {f"{n}{dia}{s}{d.year}" for n in nomes for s in ("", "st", "nd", "rd", "th")}
    formas |= {f"{dia}{s}{o}{n}{d.year}" for n in nomes for s in ("", "st", "nd", "rd", "th") for o in ("", "of")}
    # "2 de março" não pode casar dentro de "12 de março": o que vem antes não pode ser número
    return any(re.search(rf"(?<!\d){re.escape(f)}(?!\d)", p) for f in formas) or d.isoformat() in pagina


_POR_CONTA = re.compile(r"(?:cover|pay|bear|fund)s? (?:for )?(?:their|your|all) own|(?:at|own) (?:their |your )?own expense|self[- ]funded|\bunpaid\b|participation fee|registration fee")


def dinheiro(pagina: str) -> list[str]:
    """O que a página diz que paga. Só hospedagem não basta, e página que manda pagar do próprio bolso fica de fora."""
    t = normal(pagina)
    achou = [k for k, rx in _RD.items() if rx.search(t)]
    return [] if achou == ["accommodation"] or _POR_CONTA.search(t) else achou


def _palavras(t: str) -> set[str]:
    comuns = {"apply", "international", "global", "program", "programme", "students", "student", "fully", "funded", "application", "applications", "opportunity",
              "open", "leadership", "development", "young", "their", "with", "from", "for", "the", "and"}
    return {p for p in re.findall(r"[a-z]{3,}", normal(t)) if p not in comuns}


def mesmo_programa(titulo: str, pagina: str) -> bool:
    nome = _palavras(re.split(r"[:(–|]| - ", titulo)[0])
    return bool(nome) and len(nome & _palavras(pagina)) / len(nome) >= 0.7


def limpa_link(u: str) -> str:
    p = urlsplit(u)
    q = [(k, v) for k, v in parse_qsl(p.query) if not re.match(r"utm_|fbclid|gclid|ref$", k)]
    return urlunsplit((p.scheme, p.netloc, p.path, urlencode(q), ""))


def oficiais(h: str, link: str) -> list[str]:
    """Links do miolo do post que saem do site da fonte e não são rede social nem formulário."""
    casa = urlsplit(link).netloc.removeprefix("www.")
    saida: list[str] = []
    for u, _ in paginas.links(paginas.miolo(h), link):
        u = limpa_link(u.replace("http://", "https://", 1))
        if u.startswith("https://") and casa not in urlsplit(u).netloc and not SOCIAL.search(u) and u not in saida:
            saida.append(u)
    return saida[:5]


def _tipo(titulo: str, t: str) -> str:
    return "fellowship" if t == "bolsa" and "fellow" in normal(titulo) else TIPO_EN[t]


def _titulo(t: str) -> str:
    t = re.sub(r"\s*[(\[](?:fully|full|funded|paid|\$|€|£|up to)[^)\]]*[)\]]?\s*$", "", t, flags=re.I).strip()
    return t if len(t) <= 120 else t[:118].rsplit(" ", 1)[0] + "…"


class Leitor:
    """Abre cada página uma vez por rodada e respeita um teto."""

    def __init__(self, baixar: Callable[[str], bytes], pausa: float):
        self.baixar, self.pausa, self.cache, self.n = baixar, pausa, {}, 0

    def html(self, u: str) -> str | None:
        if u not in self.cache:
            if self.n >= MAX_PAGINAS:
                return None
            self.n += 1
            self.cache[u] = paginas.abrir(u, self.baixar, self.pausa)
        return self.cache[u]

    def esquece(self, urls: list[str]) -> None:
        for u in urls:
            if self.cache.get(u, "x") is None:
                del self.cache[u]

    def texto(self, u: str) -> str | None:
        h = self.html(u)
        return feeds.limpar(re.sub(r"(?is)<(script|style|noscript)\b.*?</\1>", " ", h)) if h else None


def candidatos(itens: list[tuple[feeds.Item, dict]], hoje: date) -> list[tuple[feeds.Item, dict, str, date]]:
    saida = []
    for i, f in itens:
        t = regras.tipo(i)
        if f["idioma"] != "en" or t not in TIPO_EN or regras.FORA.search(normal(i.titulo)):
            continue
        fim, lista = prazos.prazo(i.titulo, i.texto, i.publicado or hoje)
        if fim and fim >= hoje and not lista:
            saida.append((i, f, t, fim))
    return saida


def _confirma(leitor: Leitor, url: str, titulo: str, fim: date) -> tuple[bool | None, list[str]]:
    t = leitor.texto(url)
    if not t:
        return None, []
    d = dinheiro(t)
    return bool(d and tem_data(t, fim) and mesmo_programa(titulo, t)), d


def achar_novos(leitor: Leitor, itens, conhecidos: dict[str, dict], hoje: date) -> list[dict]:
    novos, usados = [], {o["source"] for o in conhecidos.values()}
    for i, f, t, fim in candidatos(itens, hoje):
        if i.link in usados:
            continue
        h = leitor.html(i.link)
        for u in oficiais(h, i.link) if h else []:
            ok, d = _confirma(leitor, u, i.titulo, fim)
            if ok:
                novos.append({"id": base.ident(u), "title": _titulo(i.titulo), "org": urlsplit(u).netloc.removeprefix("www."), "url": u, "kind": _tipo(i.titulo, t),
                              "mentions": d, "for": _para(i), "where": "check", "deadline": fim.isoformat(), "how": "robot", "source": i.link, "found_via": f["nome"]})
                break
    return novos


def _para(i: feeds.Item) -> list[str]:
    n = regras.nivel(i)
    return [b for a, b in (("graduacao", "undergrad"), ("pos", "postgrad")) if a in n]


def atualizar(raiz: Path, itens: list[tuple[feeds.Item, dict]], hoje: date, baixar=feeds.baixar, pausa: float = 0.6) -> dict:
    leitor = Leitor(baixar, pausa)
    arq = raiz / "data/global_estado.json"
    estado = json.loads(arq.read_text("utf-8")) if arq.exists() else {}
    vistos, achados = estado.get("vistos", {}), {o["id"]: o for o in estado.get("achados", [])}
    mao = json.loads((raiz / "data/global.json").read_text("utf-8"))
    dia, avisos = hoje.isoformat(), []

    def anota(o: dict, ok: bool | None) -> None:
        v = vistos.setdefault(o["id"], {"desde": dia})
        v["tentado"] = dia
        if ok:
            v["visto"], v["situacao"] = dia, "ok"
        elif ok is None:
            v["situacao"] = "sem resposta"
        else:
            v["situacao"] = "mudou"
        if not ok:
            avisos.append(f"{o['title']}: {'página não abriu' if ok is None else 'o texto oficial mudou, revisar'} ({o['url']})")

    def aberto(o: dict) -> bool:
        return not o.get("deadline") or o["deadline"] >= dia

    def confere(o: dict) -> bool | None:
        respostas = []
        for parte in [o, *o.get("extra", [])]:      # às vezes o valor está em outra página do mesmo site
            t = leitor.texto(parte["url"])
            respostas.append(tem_tudo(t, parte["evidence"]) if t else None)
        return False if False in respostas else None if None in respostas else True

    primeira = {o["id"]: confere(o) for o in mao if aberto(o)}
    for o in mao:
        if o["id"] in primeira:
            ok = primeira[o["id"]]
            if ok is None:                          # site instável merece uma segunda chance
                leitor.esquece([o["url"], *(x["url"] for x in o.get("extra", []))])
                ok = confere(o)
            anota(o, ok)
    for o in list(achados.values()):
        if aberto(o):
            anota(o, _confirma(leitor, o["url"], o["title"], date.fromisoformat(o["deadline"]))[0])
    urls = {base.canonico(o["url"]) for o in mao}
    for o in achar_novos(leitor, itens, achados, hoje):
        if base.canonico(o["url"]) not in urls:
            achados[o["id"]] = o
            vistos[o["id"]] = {"desde": dia, "tentado": dia, "visto": dia, "situacao": "ok"}

    def publica(o: dict) -> bool:
        v = vistos.get(o["id"], {})
        return aberto(o) and v.get("situacao") != "mudou" and bool(v.get("visto")) and (hoje - date.fromisoformat(v["visto"])).days <= DIAS

    achados = {k: o for k, o in achados.items() if aberto(o)}
    todos = [{**{k: v for k, v in o.items() if k not in ("evidence", "extra")}, "how": o.get("how", "hand"), "found": vistos[o["id"]].get("desde", dia), "verified": vistos[o["id"]]["visto"]}
             for o in [*mao, *achados.values()] if publica(o)]
    todos.sort(key=lambda o: (o.get("deadline") or "9999", o["title"]))
    ids = {o["id"] for o in mao} | set(achados)
    base._json(arq, {"vistos": {k: v for k, v in sorted(vistos.items()) if k in ids}, "achados": sorted(achados.values(), key=lambda o: o["id"])})
    pub = {"updated": base.agora(), "day": dia, "total": len(todos), "opportunities": todos}
    destino = raiz / "docs/en"
    destino.mkdir(parents=True, exist_ok=True)
    (raiz / "docs/data").mkdir(exist_ok=True)
    base._json(raiz / "docs/data/global.json", pub)
    (destino / "feed.xml").write_text(base.rss(
        [{"titulo": o["title"], "link": o["url"], "id": o["id"], "prazo": o.get("deadline"), "fonte": o["org"], "achado": o["found"]} for o in todos],
        pub["updated"], titulo="Porta Aberta: programs that pay", link="https://tavarestn.github.io/porta-aberta/en/",
        sobre="Funding and scholarships checked on the official page", rotulos=("Deadline", "open all year", "By")), "utf-8")
    return {**pub, "avisos": avisos}
