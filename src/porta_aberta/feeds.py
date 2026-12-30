"""Baixa e lê os feeds. Só usa a biblioteca padrão do Python."""
from __future__ import annotations

import html
import re
import urllib.request
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from datetime import date
from email.utils import parsedate_to_datetime

AGENTE = "PortaAberta/0.1 (+https://github.com/tavarestn/porta-aberta; leitor de RSS)"
LIMITE = 8_000_000


@dataclass
class Item:
    titulo: str
    link: str
    publicado: date | None = None
    categorias: list[str] = field(default_factory=list)
    texto: str = ""


def baixar(url: str, tempo: int = 40) -> bytes:
    if not url.startswith("https://"):
        raise ValueError("só aceitamos feeds com https")
    pedido = urllib.request.Request(url, headers={"User-Agent": AGENTE, "Accept": "application/rss+xml, application/xml, */*"})
    with urllib.request.urlopen(pedido, timeout=tempo) as r:  # noqa: S310
        return r.read(LIMITE)


def limpar(t: str | None) -> str:
    """Tira tags e entidades e junta os espaços."""
    t = html.unescape(t or "")
    t = re.sub(r"(?is)<(script|style).*?</\1>", " ", t)
    t = re.sub(r"(?s)<[^>]+>", " ", t)
    return re.sub(r"\s+", " ", html.unescape(t)).strip()


def _data(t: str | None) -> date | None:
    t = (t or "").strip()
    if not t:
        return None
    try:
        return parsedate_to_datetime(t).date()
    except (TypeError, ValueError):
        m = re.match(r"(\d{4})-(\d\d)-(\d\d)", t)
        return date(int(m[1]), int(m[2]), int(m[3])) if m else None


def _nome(tag: str) -> str:
    return tag.rsplit("}", 1)[-1].lower()


def _por_xml(dados: bytes) -> list[Item]:
    itens = []
    for no in ET.fromstring(dados).iter():
        if _nome(no.tag) not in ("item", "entry"):
            continue
        campo: dict[str, str] = {}
        cats: list[str] = []
        for f in no:
            n, v = _nome(f.tag), (f.text or "")
            if n == "category":
                cats.append(limpar(v or f.get("term")))
            elif n == "link":
                campo.setdefault("link", v.strip() or (f.get("href") or ""))
            else:
                campo.setdefault(n, v)
        itens.append(_montar(campo, cats))
    return itens


def _por_regex(texto: str) -> list[Item]:
    """Plano B para feeds com XML quebrado."""
    itens = []
    for bloco in re.findall(r"(?is)<item\b.*?</item>", texto):
        def pega(tag: str) -> str:
            m = re.search(rf"(?is)<{tag}\b[^>]*>(.*?)</{tag}>", bloco)
            return re.sub(r"(?s)<!\[CDATA\[(.*?)\]\]>", r"\1", m[1]) if m else ""
        cats = [limpar(re.sub(r"(?s)<!\[CDATA\[(.*?)\]\]>", r"\1", c)) for c in re.findall(r"(?is)<category\b[^>]*>(.*?)</category>", bloco)]
        itens.append(_montar({"title": pega("title"), "link": pega("link"), "pubdate": pega("pubDate"),
                              "description": pega("description"), "encoded": pega("content:encoded")}, cats))
    return itens


def _montar(c: dict[str, str], cats: list[str]) -> Item:
    texto = " ".join(limpar(c.get(k)) for k in ("description", "summary", "encoded", "content"))
    return Item(titulo=limpar(c.get("title")), link=html.unescape(c.get("link", "")).strip(),
                publicado=_data(c.get("pubdate") or c.get("published") or c.get("updated")),
                categorias=[x for x in cats if x], texto=texto.strip())


def ler(dados: bytes) -> list[Item]:
    try:
        itens = _por_xml(dados)
    except ET.ParseError:
        itens = _por_regex(dados.decode("utf-8", "replace"))
    return [i for i in itens if i.titulo and i.link.startswith("https://")]
