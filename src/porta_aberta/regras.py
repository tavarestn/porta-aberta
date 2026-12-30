"""Decide se um item é oportunidade, de que tipo e para quem. Regras simples e visíveis."""
from __future__ import annotations

import re

from .feeds import Item
from .prazos import normal

# ordem importa em caso de empate
TIPOS: dict[str, str] = {
    "bootcamp": r"bootcamp",
    "embaixador": r"embaixador|ambassador|campus lead|lider(?:es)? de campus",
    "premio": r"hackathon|\bpremio|concurso|competic|competition|\bprize|\baward|challenge|\bdesafio|\bcontest|olimpiada",
    "estagio": r"\bestagio|\btrainee|internship|jovem aprendiz",
    "evento": r"conferenc|\bsummit|symposium|simposio|\bforum\b|youth assembly|travel grant|viagem .{0,30}pag",
    "curso": r"\bcursos?\b|vagas gratuitas (?:em|para|de|com) |\bcourse|\btraining\b|capacitac|qualificac|especializac|\btrilha|\baulas?\b|\bimersao|\boficina|workshop|certificac",
    "exterior": r"intercambio|exterior|erasmus|study abroad|exchange program|\bdaad\b|chevening|fulbright|mestrado n[ao]s? |graduacao n[ao]s? ",
    "bolsa": r"\bbolsas?\b|scholarship|fellowship|\bprouni\b|\bfies\b|\bsisu\b|stipend",
    "projeto": r"\bgrants?\b|\bedital|financiamento|seed fund|microgrant|fomento",
}
_RX = {k: re.compile(v) for k, v in TIPOS.items()}

SINAL = re.compile(r"inscri|\bvagas?\b|gratuit|de graca|\bbolsas?\b|selec(?:ao|iona)|\babre\b|abert[ao]s?|\bpagas?\b|tudo pago|apply|application|deadline|fully.funded|\bfree\b|\bopen\b|\bgrant|scholarship|fellowship|\bprize|\baward|internship")
FORA = re.compile(
    r"\bcupom|sorteio|desconto|black friday|mentoria|gabarito|resultado|\brecurso\b|como estudar|o que e\b|quanto custa|quais ferramentas|"
    r"historia de|por que uma?|\bcreche|\benamed\b|\brevalida\b|dicas|\bguia (?:pratico|para|completo)|^(?:what|how|why)\b|melhores universidades|vestibular: veja|encerrad")
# concurso público de cargo não é prêmio de estudante; concurso de redação, artigo, foto etc. fica
CARGO = re.compile(r"\bconcursos?\b(?!.*(?:redacao|artigo|foto|video|ideia|inovac|monografia|cultural|desenho|literari|poesia|ciencia|startup))")
# vagas para grupos de fora do Brasil
RESTRITO = re.compile(
    r"\bafrican?s?\b|nigeri|kenya|ghana|\buganda|south africa|\bu\.?s\.? (?:high|students|citizens)|\bcanad(?:a|ian)\b|\bindia(?:n)?\b|pakistan|bangladesh|"
    r"\bukrain|\bbipoc\b|\bafrica\b|\basean\b|\bcaribbean only|west africa|\bnorth america\b|\bcommonwealth\b|\busa program\b|\bmena\b|\barab\b|\basia[- ]pacific\b")
AMERICAS = re.compile(r"\bamerica\b|latin|\bglobal\b|\bbrazil|\bbrasil|worldwide|international|south america|qualquer pais|all nationalities")

NIVEIS = {
    "medio": r"ensino medio|high school|secondary school|\benem\b|13 to 19|15 a 17|curso tecnico|cursos tecnicos",
    "graduacao": r"graduac|undergraduate|universitari|bachelor|college student|\bfaculdade|\bestagio|internship|\bfies\b|\bprouni\b|\bsisu\b",
    "pos": r"mestrado|doutorado|\bphd\b|master.?s|postgraduate|graduate student|pos.graduac|especializac|postdoc|early.career research",
}
_RN = {k: re.compile(v) for k, v in NIVEIS.items()}


def tipo(item: Item) -> str | None:
    t, c, d = normal(item.titulo), normal(" | ".join(item.categorias)), normal(item.texto[:600])
    pontos = {k: 4 * bool(rx.search(t)) + 2 * bool(rx.search(c)) + bool(rx.search(d)) for k, rx in _RX.items()}
    melhor = max(pontos, key=lambda k: pontos[k])
    if pontos[melhor] < 4:
        return None
    if pontos["exterior"] >= 4 and melhor in ("bolsa", "curso"):
        return "exterior"
    return melhor


def barrado(titulo: str) -> bool:
    """Vale também para o que já estava na lista: melhorar uma regra limpa o passado."""
    t = normal(titulo)
    return bool(FORA.search(t) or CARGO.search(t) or RESTRITO.search(t))


def serve(item: Item) -> bool:
    t = normal(item.titulo)
    if barrado(item.titulo) or not SINAL.search(t + " " + normal(item.texto[:400])):
        return False
    cats = normal(" | ".join(item.categorias))
    return not (RESTRITO.search(cats) and not AMERICAS.search(cats + " " + t))


def nivel(item: Item) -> list[str]:
    alvo = normal(item.titulo + " " + " ".join(item.categorias) + " " + item.texto[:900])
    return [k for k, rx in _RN.items() if rx.search(alvo)]
