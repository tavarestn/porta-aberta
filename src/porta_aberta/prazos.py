"""Acha o prazo de inscrição num texto, em português ou inglês."""
from __future__ import annotations

import re
import unicodedata
from datetime import date, timedelta

_PT = "janeiro fevereiro marco abril maio junho julho agosto setembro outubro novembro dezembro".split()
_EN = "january february march april may june july august september october november december".split()
MES = {n: i + 1 for lista in (_PT, _EN) for i, n in enumerate(lista)}
MES |= {n[:3]: i + 1 for i, n in enumerate(_EN)} | {"sept": 9}
_M_PT, _M_EN = "|".join(_PT), "|".join(_EN) + "|sept|" + "|".join(n[:3] for n in _EN)

_DATAS = [
    (re.compile(rf"\b(\d{{1,2}})(?:o|º|°)?\s+de\s+({_M_PT})(?:\s+de\s+(20\d\d))?\b"), "dma"),
    (re.compile(r"\b(\d{1,2})/(\d{1,2})(?:/(20\d\d|\d\d))?\b"), "num"),
    (re.compile(rf"\b({_M_EN})\.?\s+(\d{{1,2}})(?:st|nd|rd|th)?(?:,?\s+(20\d\d))?\b"), "mda"),
    (re.compile(rf"\b(\d{{1,2}})(?:st|nd|rd|th)?\s+({_M_EN})\.?,?\s+(20\d\d)\b"), "dma"),
]
# "inscrições de 19 a 23 de janeiro": o prazo é o dia 23
_FAIXA = re.compile(rf"\bde\s+\d{{1,2}}(?:o)?(?:\s+de\s+(?:{_M_PT}))?\s+a\s+(\d{{1,2}})\s+de\s+({_M_PT})(?:\s+de\s+(20\d\d))?\b")
_ANTES = re.compile(r"(inscri|candidat|prazo|deadline|apply|appl(?:y|ication)|submi|clos|regist|vagas|ate |until|by |before)")
_ATE = re.compile(r"(ate(?:\s+(?:o\s+)?dia|\s+as\s+\S+\s+de)?|deadline[^.]{0,25}|prazo[^.]{0,25}|clos(?:e|es|ing)[^.]{0,20}|until|before|\bby)\s*:?\s*$")


def normal(t: str) -> str:
    t = t.replace("º", "o").replace("°", "o")
    return "".join(c for c in unicodedata.normalize("NFD", t) if unicodedata.category(c) != "Mn").lower()


def _monta(tipo: str, m: re.Match, base: date) -> date | None:
    a, b, ano = m[1], m[2], m[3]
    try:
        if tipo == "dma":
            d, mes = int(a), MES[b]
        elif tipo == "mda":
            d, mes = int(b), MES[a]
        else:
            d, mes = int(a), int(b)
        if ano:
            y = int(ano)
            return date(y + 2000 if y < 100 else y, mes, d)
        achado = date(base.year, mes, d)
        # sem ano no texto: se já passou há mais de um mês, é do ano seguinte
        return achado if achado >= base - timedelta(days=31) else date(base.year + 1, mes, d)
    except (ValueError, KeyError):
        return None


def todos(texto: str, base: date) -> list[date]:
    """Datas que aparecem logo depois de 'até', 'deadline', 'prazo' etc., na ordem do texto."""
    t, achados = normal(texto), []
    for rx, tipo in _DATAS:
        for m in rx.finditer(t):
            janela = t[max(0, m.start() - 90):m.start()]
            if not _ATE.search(janela[-45:]):
                continue
            if not _ANTES.search(janela):
                continue
            d = _monta(tipo, m, base)
            if d and base - timedelta(days=5) <= d <= base + timedelta(days=500):
                achados.append((m.start(), d))
    for m in _FAIXA.finditer(t):
        if re.search(r"inscri|candidat", t[max(0, m.start() - 70):m.start()]):
            d = _monta("dma", m, base)
            if d and base - timedelta(days=5) <= d <= base + timedelta(days=500):
                achados.append((m.start(), d))
    achados.sort()
    return [d for _, d in achados]


def prazo(titulo: str, texto: str, base: date) -> tuple[date | None, bool]:
    """Devolve (prazo, é_lista). Uma página com muitos prazos é uma lista, sem prazo único."""
    no_titulo = todos("inscricoes " + titulo, base)
    if no_titulo:
        return no_titulo[0], False
    datas = todos(texto, base)
    if len(set(datas)) >= 5:
        return None, True
    return (datas[0], False) if datas else (None, False)
