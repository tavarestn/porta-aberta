"""Junta o novo com o que já existe, tira o que venceu e escreve os arquivos do site."""
from __future__ import annotations

import hashlib
import json
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit
from xml.sax.saxutils import escape

from . import lugares, paginas, prazos, regras
from .feeds import Item, limpar

SEM_PRAZO_DIAS = 45
MAX_DIAS_ENTRADA = 60


def canonico(link: str) -> str:
    p = urlsplit(link)
    q = urlencode([(k, v) for k, v in parse_qsl(p.query) if not k.lower().startswith(("utm_", "fbclid", "gclid"))])
    return urlunsplit(("https", p.netloc.lower().removeprefix("www."), p.path.rstrip("/"), q, ""))


def ident(link: str) -> str:
    return hashlib.sha256(canonico(link).encode()).hexdigest()[:12]


def converter(item: Item, fonte: dict, hoje: date) -> dict | None:
    if item.publicado and (hoje - item.publicado).days > MAX_DIAS_ENTRADA:
        return None
    if not regras.serve(item):
        return None
    t = regras.tipo(item)
    if not t:
        return None
    base = item.publicado or hoje
    fim, lista = prazos.prazo(item.titulo, item.texto, base)
    if fim and fim < hoje:
        return None
    return {"id": ident(item.link), "titulo": item.titulo, "link": item.link, "fonte": fonte["nome"], "idioma": fonte["idioma"],
            "tipo": t, "nivel": regras.nivel(item), "publicado": item.publicado.isoformat() if item.publicado else None,
            "prazo": fim.isoformat() if fim else None, "lista": lista, "achado": hoje.isoformat()}


def aberta(o: dict, hoje: date) -> bool:
    if o.get("prazo"):
        return o["prazo"] >= hoje.isoformat()
    if o.get("permanente"):
        return True
    ref = o.get("publicado") or o["achado"]
    return (hoje - date.fromisoformat(ref)).days <= SEM_PRAZO_DIAS


def juntar(antigas: list[dict], novas: list[dict], hoje: date) -> tuple[list[dict], int, int]:
    """Devolve (abertas, quantas entraram, quantas saíram)."""
    mapa = {o["id"]: o for o in antigas}
    entraram = 0
    for n in novas:
        if n["id"] in mapa:
            velho = mapa[n["id"]]
            mapa[n["id"]] = {**n, "achado": velho["achado"], **{k: velho[k] for k in ("cidades", "modo") if k in velho}}
            if not n["prazo"] and velho.get("prazo"):      # prazo que só apareceu dentro da página
                mapa[n["id"]]["prazo"] = velho["prazo"]
        else:
            mapa[n["id"]] = n
            entraram += 1
    abertas = [o for o in mapa.values() if aberta(o, hoje) and not regras.barrado(o["titulo"])]
    abertas.sort(key=lambda o: (o.get("prazo") or "9999", o["titulo"]))
    return abertas, entraram, len(mapa) - len(abertas)


def detalhar(abertas: list[dict], hoje: date, abrir, teto: int = 40) -> int:
    """Abre a página de cada estágio uma única vez para saber cidade, modalidade e, se faltar, o prazo."""
    n = 0
    for o in abertas:
        if o["tipo"] != "estagio" or "cidades" in o or n >= teto:
            continue
        n += 1
        h = abrir(o["link"])
        if not h:
            continue        # tenta de novo amanhã
        m = paginas.miolo(h)
        linhas, corpo = paginas.tabela(m), limpar(m)
        o["cidades"], o["modo"] = lugares.do_estagio(o["titulo"], linhas, corpo)
        if not o["prazo"] and not o["lista"]:
            fim, _ = prazos.prazo(o["titulo"], corpo, date.fromisoformat(o["publicado"]) if o["publicado"] else hoje)
            if fim and fim >= hoje:
                o["prazo"] = fim.isoformat()
    return n


def curadas(arquivo: Path, hoje: date) -> list[dict]:
    saida = []
    for c in json.loads(arquivo.read_text("utf-8")):
        o = {"id": ident(c["link"]), "idioma": "pt", "nivel": [], "prazo": None, "publicado": None, "lista": False, "achado": c.get("conferido"), **c}
        o["curada"] = True
        o["permanente"] = not o["prazo"]
        if aberta(o, hoje):
            saida.append(o)
    return saida


def gravar(raiz: Path, auto: list[dict], fixas: list[dict], estado: dict) -> dict:
    ids = {o["id"] for o in fixas}
    tudo = fixas + [o for o in auto if o["id"] not in ids]
    tudo.sort(key=lambda o: (o.get("prazo") or "9999", o["titulo"]))
    pub = {**estado, "total": len(tudo), "oportunidades": tudo}
    (raiz / "data").mkdir(exist_ok=True)
    (raiz / "docs/data").mkdir(parents=True, exist_ok=True)
    _json(raiz / "data/coletadas.json", auto)
    _json(raiz / "docs/data/oportunidades.json", pub)
    (raiz / "docs/feed.xml").write_text(rss(tudo, estado["atualizado"]), "utf-8")
    return pub


def _json(p: Path, d) -> None:
    p.write_text(json.dumps(d, ensure_ascii=False, indent=1) + "\n", "utf-8")


def rss(ops: list[dict], quando: str, titulo: str = "Porta Aberta", link: str = "https://tavarestn.github.io/porta-aberta/",
        sobre: str = "Oportunidades gratuitas para estudantes", rotulos: tuple[str, str, str] = ("Prazo", "veja no site", "Fonte")) -> str:
    prazo, sem, fonte = rotulos
    recentes = sorted(ops, key=lambda o: (o.get("achado") or "", o["titulo"]), reverse=True)[:40]
    itens = "".join(
        f"<item><title>{escape(o['titulo'])}</title><link>{escape(o['link'])}</link><guid isPermaLink=\"false\">{o['id']}</guid>"
        f"<description>{escape(f"{prazo}: {o['prazo'] or sem}. {fonte}: {o['fonte']}")}</description></item>" for o in recentes)
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<rss version="2.0"><channel>'
            f"<title>{escape(titulo)}</title><link>{escape(link)}</link><description>{escape(sobre)}</description>"
            f"<lastBuildDate>{escape(quando)}</lastBuildDate>{itens}</channel></rss>\n")


def agora() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def hoje_brasilia() -> date:
    return (datetime.now(timezone.utc) - timedelta(hours=3)).date()
