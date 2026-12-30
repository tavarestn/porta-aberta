"""Acha cidade e modalidade (presencial, híbrido, remoto) no texto de uma vaga."""
from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path

from .prazos import normal

ARQUIVO = Path(__file__).resolve().parents[2] / "data/cidades.json"
UFS = "AC AL AM AP BA CE DF ES GO MA MG MS MT PA PB PE PI PR RJ RN RO RR RS SC SE SP TO".split()
# nomes de município que também são palavras comuns ou nomes de empresa
AMBIGUOS = {"Central", "Globo", "Planalto", "Boa Vista do Sul", "Feira Nova", "Paulista", "Bom Sucesso", "Itaú", "Natura", "Triunfo", "Industrial",
            "Tecnologia", "Bonito", "Soledade", "Esperança", "Serra", "Areia", "Vitória", "Nova Aurora", "Formosa", "União", "Brasil Novo", "Bom Jesus"}
_ANTES = r"(?:\b(?:em|no|na|para|de|do|e|ou)\s+|[:,(/|]\s*|^\s*)"
_CAP = r"[A-ZÀ-Ý][\wà-ÿ'’-]+"
_LIGA = r"(?:\s+(?:d[aeo]s?|e|do)\s+|\s+|-)"
_NOME = re.compile(rf"(?={_ANTES}({_CAP}(?:{_LIGA}{_CAP}){{0,4}}))")


@lru_cache
def cidades() -> dict[str, list[str]]:
    return json.loads(ARQUIVO.read_text("utf-8"))


def _uf_perto(texto: str, fim: int) -> str | None:
    m = re.match(r"\s*(?:\(|,|/|-|–)\s*([A-Z]{2})\b", texto[fim:fim + 8])
    return m[1] if m and m[1] in UFS else None


def achar(texto: str) -> list[str]:
    """Cidades na ordem em que aparecem. Só conta nome com inicial maiúscula depois de 'em', ':', vírgula etc."""
    base, vistos, saida, ate = cidades(), set(), [], -1
    for m in _NOME.finditer(texto):
        if m.start(1) < ate:
            continue
        partes = re.split(r"(\s+|-)", m[1])
        for n in range(len(partes), 0, -2):       # tenta o nome mais comprido primeiro
            nome = "".join(partes[:n]).strip(" -")
            if nome not in base:
                continue
            fim = m.start(1) + len(nome)
            uf = _uf_perto(texto, fim)
            if nome in AMBIGUOS and not uf:
                break
            opcoes = base[nome]
            uf = uf if uf in opcoes else (opcoes[0] if len(opcoes) == 1 or _capital(nome) else None)
            rotulo = f"{nome}, {uf}" if uf else nome
            if nome not in vistos:
                vistos.add(nome)
                saida.append(rotulo)
            ate = fim
            break
    return saida


CAPITAIS = {"Rio Branco", "Maceió", "Manaus", "Macapá", "Salvador", "Fortaleza", "Brasília", "Vitória", "Goiânia", "São Luís", "Belo Horizonte", "Campo Grande",
            "Cuiabá", "Belém", "João Pessoa", "Recife", "Teresina", "Curitiba", "Rio de Janeiro", "Natal", "Porto Velho", "Boa Vista", "Porto Alegre",
            "Florianópolis", "Aracaju", "São Paulo", "Palmas"}


def _capital(nome: str) -> bool:
    return nome in CAPITAIS


_NEGA = re.compile(r"(?:nao|sem|nem)\s+(?:\w+\s+){0,3}(?:remot|home office)")


def modos(texto: str) -> list[str]:
    t = normal(texto)
    saida = []
    if re.search(r"hibrid|dias? (?:presenciais?|no escritorio)|em home office,", t):
        saida.append("hibrido")
    if re.search(r"\bpresencia(?:l|is)\b", t) and "hibrido" not in saida or re.search(r"presencial ou hibrid|ou presencial", t):
        saida.append("presencial")
    remoto = re.search(r"\bremot[oa]s?\b|100% (?:online|a distancia)|trabalho a distancia|teletrabalho|\bhome office\b", t)
    if remoto and not _NEGA.search(t) and "hibrido" not in saida:
        saida.append("remoto")
    return saida


def do_estagio(titulo: str, linhas: list[tuple[str, str]], corpo: str) -> tuple[list[str], list[str]]:
    """Ordem de confiança: linha 'Local' ou 'Cidade' da tabela, título, linha 'Formato', primeiros parágrafos."""
    def campo(rx: str) -> str:
        return " | ".join(v for k, v in linhas if re.search(rx, normal(k)))

    local, formato = campo(r"\b(local|cidades?|onde|localizacao|lotacao|unidades?)\b"), campo(r"\b(formato|modelo|modalidade|jornada|duracao|regime)\b")
    # "em Campinas, para quem mora em Campinas, Hortolândia..." é vaga em Campinas
    antes = re.split(r"(?i),?\s+para quem mora\b", local)[0]
    lugar = achar(antes) or achar(local) or achar(titulo) or achar(formato) or achar(corpo[:1200])[:1]
    modo = modos(" . ".join(x for x in (local, formato, titulo) if x)) or modos(corpo[:1500])
    return lugar, modo
