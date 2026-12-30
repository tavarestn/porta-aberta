import json
import shutil
from datetime import date
from pathlib import Path

import pytest

from porta_aberta import base, cli, feeds, prazos, regras

HOJE = date(2026, 12, 29)
RAIZ = Path(__file__).resolve().parents[1]


def rss(*itens, quebrado=False):
    corpo = "".join(
        f"<item><title><![CDATA[{i['t']}]]></title><link>{i.get('l', 'https://ex.org/' + str(n))}</link>"
        f"<pubDate>{i.get('d', 'Mon, 28 Dec 2026 10:00:00 -0300')}</pubDate>"
        + "".join(f"<category><![CDATA[{c}]]></category>" for c in i.get("c", []))
        + f"<description><![CDATA[<p>{i.get('x', '')}</p>]]></description></item>" for n, i in enumerate(itens))
    return (f"<rss version='2.0'><channel><title>x</title>{'&nbsp;<b>' if quebrado else ''}{corpo}</channel></rss>").encode()


@pytest.mark.parametrize("texto,esperado", [
    ("Inscrições abertas até 15 de janeiro de 2027.", date(2027, 1, 15)),
    ("As inscrições vão até o dia 1º de fevereiro.", date(2027, 2, 1)),
    ("Candidaturas até 07/01/2027, às 23h59.", date(2027, 1, 7)),
    ("Inscrições até 9/1.", date(2027, 1, 9)),
    ("Deadline: January 31, 2027. Applications are open.", date(2027, 1, 31)),
    ("Applications close on 31 January 2027.", date(2027, 1, 31)),
    ("Inscrições para o Sisu estarão abertas de 19 a 23 de janeiro. Lista de espera até 29 de janeiro.", date(2027, 1, 23)),
    ("O curso começa em 10 de março de 2027 e tem 40 horas.", None),
    ("A última edição recebeu inscrições até 10 de maio de 2025.", None),
])
def test_prazo_no_texto(texto, esperado):
    assert prazos.prazo("Título", texto, HOJE)[0] == esperado


def test_pagina_com_muitos_prazos_vira_lista():
    texto = " ".join(f"Inscrições até {d} de janeiro de 2027." for d in (4, 9, 11, 15, 20))
    assert prazos.prazo("Melhores bolsas do mês", texto, HOJE) == (None, True)


def item(t, c=(), x=""):
    return feeds.Item(t, "https://ex.org/a", HOJE, list(c), x)


@pytest.mark.parametrize("titulo,tipo", [
    ("Prefeitura abre 150 vagas gratuitas em curso de Python", "curso"),
    ("Escola abre 6 mil vagas gratuitas em Python e IA", "curso"),
    ("Senai abre 6 mil vagas gratuitas com Python", "curso"),
    ("Simpósio global: viagem à Ásia com tudo pago", "evento"),
    ("Bootcamp de dados tem 2 mil bolsas", "bootcamp"),
    ("Governo turco oferece bolsas para mestrado no exterior", "exterior"),
    ("Hospital abre estágio em tecnologia com bolsa", "estagio"),
    ("Student Innovation Prize 2027: apply now", "premio"),
    ("Global Youth Summit 2027 (Fully Funded)", "evento"),
    ("Programa de embaixadores universitários abre inscrições", "embaixador"),
])
def test_tipo(titulo, tipo):
    assert regras.serve(item(titulo)) and regras.tipo(item(titulo)) == tipo


@pytest.mark.parametrize("titulo,cats", [
    ("O que é o GRE e como a prova funciona", []),
    ("Concurso de prefeitura tem técnico em TI a R$ 2.432", []),
    ("What Scholarship Applications Don’t Always Capture", ["America"]),
    ("Commonwealth Fellowship 2027", ["Fellowships"]),
    ("Cupom de desconto em curso de inglês", []),
    ("Fellowship 2027 for African Professionals", ["Fellowships", "Africa"]),
    ("Health Training 2027", ["Training", "Africa"]),
    ("Prefeitura abre creches no domingo", []),
])
def test_fica_de_fora(titulo, cats):
    assert not regras.serve(item(titulo, cats, "inscrições abertas"))


def test_concurso_de_redacao_fica():
    i = item("Concurso de redação para estudantes abre inscrições")
    assert regras.serve(i) and regras.tipo(i) == "premio"


def test_programa_global_fica():
    assert regras.serve(item("Education Grant 2027", ["Grants", "Africa", "America", "Asia"], "Deadline January 10, 2027"))


def test_feed_quebrado_ainda_e_lido():
    itens = feeds.ler(rss({"t": "Curso gratuito", "x": "a"}, quebrado=True))
    assert [i.titulo for i in itens] == ["Curso gratuito"]


def test_so_aceita_link_https():
    assert feeds.ler(rss({"t": "x", "l": "http://ex.org/a"}, {"t": "y", "l": "javascript:alert(1)"})) == []


def test_mesmo_link_com_rastreio_e_um_so():
    assert base.ident("https://www.ex.org/a/?utm_source=x") == base.ident("https://ex.org/a")


def test_vencida_sai_e_data_do_achado_fica():
    velha = {"id": "1", "titulo": "a", "prazo": "2026-12-28", "achado": "2026-12-01"}
    fica = {"id": "2", "titulo": "b", "prazo": "2027-01-10", "achado": "2026-12-01"}
    abertas, entraram, sairam = base.juntar([velha, fica], [{**fica, "achado": "2026-12-29"}], HOJE)
    assert [o["id"] for o in abertas] == ["2"] and abertas[0]["achado"] == "2026-12-01"
    assert (entraram, sairam) == (0, 1)


def test_sem_prazo_sai_depois_de_45_dias():
    o = {"id": "1", "titulo": "a", "prazo": None, "publicado": "2026-11-01", "achado": "2026-11-01"}
    assert not base.aberta(o, HOJE)


@pytest.fixture
def pasta(tmp_path):
    (tmp_path / "data").mkdir()
    shutil.copy(RAIZ / "data/curadas.json", tmp_path / "data")
    (tmp_path / "fontes.toml").write_text('[[fonte]]\nnome="A"\nfeed="https://a.org/f"\nidioma="pt"\n[[fonte]]\nnome="B"\nfeed="https://b.org/f"\nidioma="en"\n')
    return tmp_path


def test_uma_fonte_fora_do_ar_nao_derruba_as_outras(pasta):
    def baixar(url):
        if "b.org" in url:
            raise TimeoutError
        return rss({"t": "Curso gratuito de SQL abre 50 vagas", "x": "Inscrições até 20 de janeiro de 2027."})
    r = cli.atualizar(pasta, HOJE, baixar)
    assert [f["ok"] for f in r["fontes"]] == [True, False]
    achou = [o for o in r["oportunidades"] if o["fonte"] == "A"]
    assert achou[0]["prazo"] == "2027-01-20" and achou[0]["tipo"] == "curso"
    # rodar de novo não duplica
    r2 = cli.atualizar(pasta, HOJE, baixar)
    assert r2["novas"] == 0 and r2["total"] == r["total"]


def test_nao_guarda_o_texto_das_fontes(pasta):
    cli.atualizar(pasta, HOJE, lambda u: rss({"t": "Curso gratuito de SQL", "x": "FRASE-SECRETA inscrições até 20 de janeiro de 2027."}))
    assert "FRASE-SECRETA" not in (pasta / "docs/data/oportunidades.json").read_text("utf-8")


def test_curadas_validas():
    lista = json.loads((RAIZ / "data/curadas.json").read_text("utf-8"))
    assert len({base.ident(c["link"]) for c in lista}) == len(lista)
    for c in lista:
        assert c["link"].startswith("https://") and c["titulo"] and c["ganha"] and c["quem"]
        assert c["tipo"] in {*regras.TIPOS, "beneficio"} and set(c["nivel"]) <= set(regras.NIVEIS)
        assert c["prazo"] is None or date.fromisoformat(c["prazo"])


def test_fontes_validas():
    import tomllib
    fs = tomllib.loads((RAIZ / "fontes.toml").read_text("utf-8"))["fonte"]
    assert all(f["feed"].startswith("https://") and f["idioma"] in ("pt", "en") for f in fs)
