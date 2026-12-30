"""Versão global em inglês: só entra o que o robô consegue confirmar na página oficial.

Dois caminhos:
1. data/global.json, escrita à mão. Cada item traz trechos ("evidence") que precisam continuar na página oficial.
2. Achados do robô: o link oficial que aparece no post de uma fonte em inglês só entra se a página oficial
   disser o mesmo prazo e falar de dinheiro (bolsa, prêmio, viagem paga).
Item que não é confirmado há mais de DIAS dias some do site; se a página abriu e o trecho sumiu, some na hora.
Quando a página troca o prazo e o resto continua igual, o robô adota a data nova sozinho (ver renova).
"""
from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Callable
from datetime import date, timedelta
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from . import base, feeds, paginas, prazos, regras
from .prazos import normal

DIAS = 7
MAX_PAGINAS = 170
TENTATIVAS = 3          # quantos dias o robô volta a um post que não passou na conferência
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


# De casa ("home"), viagem paga ("trip") ou mudança ("move"). O robô só afirma o que a página oficial diz.
_REMOTO = re.compile(
    r"(?:fully|100%|entirely|completely) (?:remote|online|virtual)|(?:work|works|working|participate|contribute) remotely|work from (?:home|anywhere)|"
    r"(?:remote|online|virtual) (?:fellowship|internship|programme?|hackathon|competition|contest|challenge|position|role|residency|accelerator)|(?:held|takes? place|run) (?:entirely )?(?:online|virtually|remotely)")
_NAO_REMOTO = re.compile(r"(?:not|no|never) (?:a |an |offer(?:ed)? |available |possible )?(?:fully )?(?:remote|online|virtual)|in[- ]person (?:program|only|fellowship|internship)|relocat")
REGIOES = {
    "africa": r"\bafrican?s?\b|nigeri|kenya|ghana|uganda|tanzania|ethiopia|rwanda|south africa|zambia|zimbabwe|senegal|cameroon",
    "asia": r"\basia(?:ns?)?\b|\basean\b|\bindia(?:ns?)?\b|pakistan|bangladesh|nepal|sri lanka|indonesia|philippin|vietnam|malaysia",
    "europe": r"\beurope(?:ans?)?\b|\beu (?:citizens|students|residents)|ukrain|balkan",
    "latam": r"latin america|south america|central america|caribbean|\bbrazil|mexic|colombia|argentin|\bchile|\bperu\b",
    "mena": r"\bmena\b|middle east|\barab\b|north africa",
    "namerica": r"\bu\.?s\.? (?:students|citizens|residents)|\bcanadians?\b|north america",
    "oceania": r"\boceania\b|\bpacific island|new zealand|\baustralians?\b",
}
_RREG = {k: re.compile(v) for k, v in REGIOES.items()}
_GENTE = r"students?|applicants?|people|citizens?|youths?|women|professionals?|leaders?|journalists?|researchers?|founders?|entrepreneurs?|artists?|writers?|scholars?|graduates?"
# "to" sozinho é destino da viagem, e "from" sem gente antes é quem paga: nenhum dos dois diz quem pode
_PARA_QUEM = re.compile(
    rf"\b(?:for|(?:open|available|offered) to|(?:{_GENTE}) from)\b (?:young |emerging |aspiring |early[- ]career |women |female |the |all |outstanding |final[- ]year )*(?=(.{{0,60}}))")
_DESTINO = re.compile(r" (?:to|travel|trip) .*|\b(?:international|global|worldwide)\b.*")


def lugar(pagina: str, tipo: str) -> str | None:
    t = normal(pagina)
    if _REMOTO.search(t) and not _NAO_REMOTO.search(t):
        return "home"
    return "trip" if tipo == "travel" else None


def regioes(titulo: str) -> list[str]:
    """Só quando o título diz para quem é ("for young Africans"). Lugar onde acontece não conta."""
    t = normal(titulo)
    quem = " | ".join(_DESTINO.sub("", m[1]) for m in _PARA_QUEM.finditer(t)) + " | " + (t if re.search(r"\b(?:african|asian|european|latin american|arab) (?:women|youth|students|professionals|leaders|storytell|journalis|entrepreneur)", t) else "")
    return [k for k, rx in _RREG.items() if rx.search(quem)]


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


_COM_DATA = re.compile(r"\b(?:" + "|".join(m[:3].lower() for m in _MES) + r")[a-z]*\.? ?\d|\d(?:st|nd|rd|th)? (?:of )?(?:" + "|".join(m[:3].lower() for m in _MES) + r")|\b20\d\d\b")


def sem_data(trechos: list[str]) -> list[str]:
    return [t for t in trechos if not _COM_DATA.search(normal(t))]


def renova(o: dict, textos: dict[str, str | None], hoje: date) -> date | None:
    """Prazo novo na página oficial. Só aceita se o que ela paga continua escrito e se existe uma única data futura de prazo."""
    if not o.get("deadline"):
        return None
    provas = [(p["url"], sem_data(p["evidence"])) for p in [o, *o.get("extra", [])]]
    if not any(t for _, t in provas):
        return None                                 # nada além da data para conferir: melhor uma pessoa olhar
    if any(t and not tem_tudo(textos.get(u) or "", t) for u, t in provas):
        return None
    velho = date.fromisoformat(o["deadline"])
    datas = {d for d in prazos.todos(textos.get(o["url"]) or "", hoje) if d > hoje and d != velho}
    return datas.pop() if len(datas) == 1 else None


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
    t = re.sub(r"\s*[(\[](?:fully|full|funded|paid|us\$|\$|€|£|up to)[^)\]]*(?:[)\]]|$)", "", t, flags=re.I).strip()
    if sum(c.isupper() for c in t) > 0.7 * sum(c.isalpha() for c in t) and len(t) > 25:       # título todo em maiúsculas
        t = re.sub(r"\b(At|Of|And|In|For|The|To|A)\b", lambda m: m[0].lower() if m.start() else m[0], t.title()).replace("Phd", "PhD")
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


def candidatos(itens: list[tuple[feeds.Item, dict]], hoje: date, ler: Callable[[str], str | None] = lambda _: None, pular: frozenset | set = frozenset()):
    """Um por vez, para a leitura das páginas parar quando o teto acabar."""
    for i, f in itens:
        t = regras.tipo(i)
        if f["idioma"] != "en" or t not in TIPO_EN or i.link in pular or regras.FORA.search(normal(i.titulo)):
            continue
        fim, lista = prazos.prazo(i.titulo, i.texto, i.publicado or hoje)
        if not fim and not lista and (h := ler(i.link)):        # muito feed só manda o começo do texto
            fim, lista = prazos.prazo(i.titulo, feeds.limpar(paginas.miolo(h)), i.publicado or hoje)
        if fim and fim >= hoje and not lista:
            yield i, f, t, fim


def _confirma(leitor: Leitor, url: str, titulo: str, fim: date) -> tuple[bool | None, list[str]]:
    t = leitor.texto(url)
    if not t:
        return None, []
    d = dinheiro(t)
    return bool(d and tem_data(t, fim) and mesmo_programa(titulo, t)), d


def achar_novos(leitor: Leitor, itens, conhecidos: dict[str, dict], hoje: date, pular: frozenset | set = frozenset()) -> tuple[list[dict], set[str]]:
    """Devolve (confirmados, posts lidos que não passaram)."""
    novos, recusados, usados = [], set(), {o["source"] for o in conhecidos.values()} | set(pular)
    for i, f, t, fim in candidatos(itens, hoje, leitor.html, usados):
        h = leitor.html(i.link)
        for u in oficiais(h, i.link) if h else []:
            ok, d = _confirma(leitor, u, i.titulo, fim)
            if ok:
                tipo, reg = _tipo(i.titulo, t), regioes(i.titulo)
                novos.append({"id": base.ident(u), "title": _titulo(i.titulo), "org": urlsplit(u).netloc.removeprefix("www."), "url": u, "kind": tipo,
                              "mentions": d, "for": _para(i), "where": "some" if reg else "check", "from": reg, "place": lugar(leitor.texto(u) or "", tipo),
                              "deadline": fim.isoformat(), "how": "robot", "source": i.link, "found_via": f["nome"]})
                break
        else:
            if h:
                recusados.add(i.link)
    return novos, recusados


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
    # prazo novo que o robô já tinha achado. Se alguém atualizar a lista à mão, vale a lista
    renovados = {o["id"]: r for o in mao if (r := estado.get("renovados", {}).get(o["id"])) and r > (o.get("deadline") or "9999")}
    mao = [{**o, "deadline": renovados[o["id"]], "renewed": True} if o["id"] in renovados else o for o in mao]
    recusados = {k: v for k, v in estado.get("recusados", {}).items() if v["dia"] >= (hoje - timedelta(days=60)).isoformat()}

    def anota(o: dict, ok: bool | None) -> None:
        v = vistos.setdefault(o["id"], {"desde": dia})
        v["tentado"] = dia
        if ok:
            v["visto"], v["situacao"] = dia, "ok"
            v.pop("ruim", None)
        else:
            v["situacao"] = "sem resposta" if ok is None else "mudou"
            v.setdefault("ruim", dia)
            avisos.append(f"{o['title']}: {'página não abriu' if ok is None else 'o texto oficial mudou, revisar'} desde {v['ruim']} ({o['url']})")

    def aberto(o: dict) -> bool:
        return not o.get("deadline") or o["deadline"] >= dia

    def confere(o: dict) -> bool | None:
        respostas = []
        for parte in [o, *o.get("extra", [])]:      # às vezes o valor está em outra página do mesmo site
            t, provas = leitor.texto(parte["url"]), parte["evidence"]
            if o.get("renewed"):                    # a data do trecho é a antiga: confere a nova
                ok = tem_tudo(t or "", sem_data(provas)) if sem_data(provas) else True
                respostas.append((ok and (parte is not o or tem_data(t, date.fromisoformat(o["deadline"])))) if t else None)
            else:
                respostas.append(tem_tudo(t, provas) if t else None)
        return False if False in respostas else None if None in respostas else True

    def paginas_de(o: dict) -> list[str]:
        return [o["url"], *(x["url"] for x in o.get("extra", []))]

    # aberta: confere. Fechada: volta uma vez por semana para ver se abriu de novo
    primeira = {o["id"]: confere(o) for o in mao if aberto(o)}
    for n, o in enumerate(mao):
        fechada = not aberto(o)
        if fechada and hashlib.sha256(o["id"].encode()).digest()[0] % 7 != hoje.toordinal() % 7:
            continue
        ok = False if fechada else primeira[o["id"]]
        if ok is None:                              # site instável merece uma segunda chance
            leitor.esquece(paginas_de(o))
            ok = confere(o)
        if ok is False and (novo := renova(o, {u: leitor.texto(u) for u in paginas_de(o)}, hoje)):
            o = mao[n] = {**o, "deadline": novo.isoformat(), "renewed": True}
            renovados[o["id"]], ok, fechada = o["deadline"], True, False
            avisos.append(f"{o['title']}: prazo novo {novo:%d/%m/%Y} achado pelo robô, bom conferir ({o['url']})")
        if not fechada:
            anota(o, ok)
    for o in list(achados.values()):
        if aberto(o):
            anota(o, _confirma(leitor, o["url"], o["title"], date.fromisoformat(o["deadline"]))[0])
            if "place" not in o and (t := leitor.texto(o["url"])):      # achado de antes desta versão
                o["place"], o["from"] = lugar(t, o["kind"]), regioes(o["title"])
    urls = {base.canonico(o["url"]) for o in mao}
    novos, falhou = achar_novos(leitor, itens, achados, hoje, {k for k, v in recusados.items() if v["vezes"] >= TENTATIVAS or v["dia"] == dia})
    for k in falhou:
        recusados[k] = {"dia": dia, "vezes": recusados.get(k, {}).get("vezes", 0) + 1}
    for o in novos:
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
    base._json(arq, {"vistos": {k: v for k, v in sorted(vistos.items()) if k in ids}, "achados": sorted(achados.values(), key=lambda o: o["id"]),
                     "renovados": dict(sorted(renovados.items())), "recusados": dict(sorted(recusados.items()))})
    pub = {"updated": base.agora(), "day": dia, "total": len(todos), "opportunities": todos}
    destino = raiz / "docs/en"
    destino.mkdir(parents=True, exist_ok=True)
    (raiz / "docs/data").mkdir(exist_ok=True)
    base._json(raiz / "docs/data/global.json", pub)
    (destino / "feed.xml").write_text(base.rss(
        [{"titulo": o["title"], "link": o["url"], "id": o["id"], "prazo": o.get("deadline"), "fonte": o["org"], "achado": o["found"]} for o in todos],
        pub["updated"], titulo="Porta Aberta: programs that pay", link="https://tavarestn.github.io/porta-aberta/en/",
        sobre="Funding and scholarships checked on the official page", rotulos=("Deadline", "open all year", "By")), "utf-8")
    graves = [f"{o['title']}: {v['situacao']} desde {v['ruim']} ({o['url']})" for o in mao
              if (v := vistos.get(o["id"], {})).get("ruim") and aberto(o) and (v["situacao"] == "mudou" or (hoje - date.fromisoformat(v["ruim"])).days >= 3)]
    return {**pub, "avisos": avisos, "graves": graves, "renovados": len(renovados)}
