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


# ---------- cidade e modalidade dos estágios ----------
from porta_aberta import lugares, oficial, paginas  # noqa: E402


@pytest.mark.parametrize("titulo,linhas,cidades,modo", [
    ("Estágio X", [("Local", "São Paulo, presencial ou híbrido conforme a vaga")], ["São Paulo, SP"], ["hibrido", "presencial"]),
    ("Estágio X", [("Cidades", "São Paulo, Santos e Andradina (SP) e Três Lagoas (MS)"), ("Duração", "12 meses, presencial")],
     ["São Paulo, SP", "Santos, SP", "Andradina, SP", "Três Lagoas, MS"], ["presencial"]),
    ("Aprendiz em Campinas", [("Local", "Presencial em Campinas, para quem mora em Campinas, Hortolândia ou Sumaré")], ["Campinas, SP"], ["presencial"]),
    ("Estágio em QA", [("Formato", "Quem mora em Belo Horizonte e região faz 3 dias presenciais e 2 em home office")], ["Belo Horizonte, MG"], ["hibrido"]),
    ("Valgroup abre estágio em Lorena", [], ["Lorena, SP"], []),
    ("Estágio em dados", [("Local", "100% remoto, de qualquer lugar do Brasil")], [], ["remoto"]),
    ("Estágio em dados", [("Modelo", "Presencial, sem home office"), ("Local", "Recife")], ["Recife, PE"], ["presencial"]),
])
def test_lugar_do_estagio(titulo, linhas, cidades, modo):
    assert lugares.do_estagio(titulo, linhas, "") == (cidades, modo)


def test_nome_repetido_em_varios_estados_fica_sem_uf():
    assert lugares.achar("Vaga em Bom Jesus da Lapa") == ["Bom Jesus da Lapa, BA"]
    assert lugares.achar("Vaga em São Domingos") == ["São Domingos"]
    assert lugares.achar("Vaga em São Domingos (GO)") == ["São Domingos, GO"]


PAGINA = b"<article><table><tr><td>Local</td><td>Recife, h&iacute;brido</td></tr><tr><td>Prazo</td><td>Inscri&ccedil;&otilde;es at&eacute; 20 de janeiro de 2027</td></tr></table></article>"


def test_detalhar_le_uma_vez_so_e_guarda():
    o = {"id": "1", "tipo": "estagio", "titulo": "Estágio Y", "link": "https://ex.org/y", "prazo": None, "lista": False, "publicado": "2026-12-28", "achado": "2026-12-28"}
    pedidos = []
    abrir = lambda u: pedidos.append(u) or PAGINA.decode()  # noqa: E731
    assert base.detalhar([o], HOJE, abrir) == 1
    assert (o["cidades"], o["modo"], o["prazo"]) == (["Recife, PE"], ["hibrido"], "2027-01-20")
    assert base.detalhar([o], HOJE, abrir) == 0 and len(pedidos) == 1
    novo = {k: v for k, v in o.items() if k not in ("cidades", "modo")} | {"prazo": None}
    assert base.juntar([o], [novo], HOJE)[0][0]["cidades"] == ["Recife, PE"]
    assert base.juntar([o], [novo], HOJE)[0][0]["prazo"] == "2027-01-20"


def test_pagina_que_nao_abre_e_tentada_de_novo():
    o = {"id": "1", "tipo": "estagio", "titulo": "Estágio Y", "link": "https://ex.org/y", "prazo": None, "lista": False, "publicado": None, "achado": "2026-12-28"}
    base.detalhar([o], HOJE, lambda u: None)
    assert "cidades" not in o


def test_respeita_robots():
    paginas._ROBOS.clear()
    web = {"https://fechado.org/robots.txt": b"User-agent: *\nDisallow: /", "https://fechado.org/a": b"x"}
    assert paginas.abrir("https://fechado.org/a", web.__getitem__, 0) is None
    paginas._ROBOS.clear()


# ---------- versão global, só com página oficial ----------
@pytest.mark.parametrize("texto,ok", [
    ("Applications close January 31, 2027.", True), ("by 31st January 2027", True), ("Jan 31, 2027", True), ("deadline 2027-01-31", True),
    ("January 31, 2026", False), ("131 January 2027", False), ("January 3, 2027", False),
])
def test_data_na_pagina_oficial(texto, ok):
    assert oficial.tem_data(texto, date(2027, 1, 31)) is ok


def test_trecho_aguenta_tag_no_meio_e_aspas():
    assert oficial.tem_tudo("Next deadline: January 3 rd 2027", ["January 3rd 2027"])
    assert not oficial.tem_tudo("Next deadline: April 1 2027", ["January 3rd 2027"])
    assert not oficial.tem_tudo("qualquer coisa", [])


def mundo(tmp_path, paginas_web, mao=()):
    paginas._ROBOS.clear()
    (tmp_path / "data").mkdir(exist_ok=True)
    (tmp_path / "data/global.json").write_text(json.dumps(list(mao)), "utf-8")

    def baixar(u):
        if u not in paginas_web:
            raise OSError("fora do ar")
        return paginas_web[u].encode()
    return lambda itens, hoje: oficial.atualizar(tmp_path, itens, hoje, baixar, 0)


MAO = {"id": "x", "title": "X Grant", "org": "X", "url": "https://x.org/grant", "kind": "project", "gives": "US$1", "who": "Anyone", "where": "worldwide", "for": [],
       "deadline": "2027-02-01", "evidence": ["February 1, 2027", "$5,000"]}


def test_item_da_lista_precisa_estar_na_pagina_oficial(tmp_path):
    web = {"https://x.org/grant": "<p>Deadline: February 1, 2027. We give $5,000.</p>"}
    roda = mundo(tmp_path, web, [MAO])
    r = roda([], HOJE)
    assert [o["id"] for o in r["opportunities"]] == ["x"] and r["opportunities"][0]["verified"] == "2026-12-29"
    assert "evidence" not in r["opportunities"][0]
    web.clear()                                             # site fora do ar: fica até 7 dias
    assert roda([], date(2027, 1, 4))["total"] == 1
    assert roda([], date(2027, 1, 6))["total"] == 0
    web["https://x.org/grant"] = "<p>Applications are closed.</p>"      # página mudou: sai na hora
    r = roda([], date(2027, 1, 7))
    assert r["total"] == 0 and "mudou" in r["avisos"][0]


def test_vencida_sai(tmp_path):
    web = {"https://x.org/grant": "Deadline: February 1, 2027. We give $5,000."}
    assert mundo(tmp_path, web, [MAO])([], date(2027, 2, 2))["total"] == 0


def achado(texto_oficial, tmp_path, titulo="Blue Ocean Fellowship 2027 (Fully Funded)", link="https://blueocean.org/apply?utm_source=y"):
    post = f'<article><p>x</p><a href="https://facebook.com/a">f</a><a href="{link}">Official page</a></article>'
    web = {"https://feed.org/p": post, "https://blueocean.org/apply": texto_oficial}
    i = feeds.Item(titulo, "https://feed.org/p", HOJE, [], "Apply now. Deadline: January 31, 2027. Fully funded.")
    return mundo(tmp_path, web)([(i, {"nome": "Feed", "idioma": "en"})], HOJE)["opportunities"]


def test_robo_so_aceita_quando_prazo_e_dinheiro_batem(tmp_path):
    [o] = achado("Blue Ocean Fellowship. Apply by 31 January 2027. Fellows receive a stipend and travel costs.", tmp_path)
    assert (o["title"], o["url"], o["kind"], o["how"], o["mentions"]) == ("Blue Ocean Fellowship 2027", "https://blueocean.org/apply", "fellowship", "robot", ["stipend", "travel"])


@pytest.mark.parametrize("texto", [
    "Blue Ocean Fellowship. Apply by 28 February 2027. Fellows receive a stipend.",     # prazo diferente
    "Blue Ocean Fellowship. Apply by 31 January 2027. Join our community.",             # não fala em dinheiro
    "Blue Ocean Fellowship. Apply by 31 January 2027. Fellows cover their own travel. Partial travel grants for some.",
    "Blue Ocean Fellowship. Apply by 31 January 2027. Accommodation in town is easy to find.",
    "Another thing. Deadline 31 January 2027. Stipend.",                                # outro programa
])
def test_robo_recusa(tmp_path, texto):
    assert achado(texto, tmp_path) == []


def test_lista_global_bem_formada():
    lista = json.loads((RAIZ / "data/global.json").read_text("utf-8"))
    assert len({o["id"] for o in lista}) == len(lista) >= 30
    for o in lista:
        assert o["url"].startswith("https://") and o["evidence"] and o["gives"] and o["who"]
        assert o["kind"] in {"project", "scholarship", "fellowship", "travel", "internship", "prize"} and o["where"] in {"worldwide", "some"}
        assert o["deadline"] is None or date.fromisoformat(o["deadline"])


# ---------- v0.3: de casa, região, prazo renovado ----------
@pytest.mark.parametrize("texto,tipo,esperado", [
    ("A fully remote, 12-week program with a stipend.", "fellowship", "home"), ("The competition is held entirely online.", "prize", "home"),
    ("Online hackathon with cash prizes", "prize", "home"), ("This is an in-person program. Online competition archive.", "prize", None),
    ("The role is not remote.", "internship", None), ("Work remotely or relocate to Berlin.", "fellowship", None), ("Flights and hotel are paid.", "travel", "trip"),
])
def test_lugar_do_programa(texto, tipo, esperado):
    assert oficial.lugar(texto, tipo) == esperado


@pytest.mark.parametrize("titulo,esperado", [
    ("Hyundai Scholarships 2027 for young Africans to study at SOAS, UK", ["africa"]), ("Leadership Camp 2027 in Africa", []), ("Global Youth Prize 2027", []),
    ("Tech Fellowship 2027: Applications Open for African Women", ["africa"]), ("Fellowship for journalists from Latin America", ["latam"]), ("European Investment Bank Prize 2027", []),
    # destino da viagem não é regra de quem pode
    ("Leadership Camp 2027 (Fully Funded to Nairobi, Kenya)", []), ("Fully Funded trip to Indonesia for students worldwide", []), ("Youth Summit 2027: travel to Brazil", []),
    ("Scholarships for international students in South Africa", []), ("Exchange for Europeans to South Africa", ["europe"]), ("Fully Funded to Kenya for young Africans", ["africa"]),
    ("Grant open to African founders", ["africa"]), ("Fellowship for women in Africa", ["africa"]),
    ("Research grant from the European Union", []), ("Grants for artists from Latin America to travel to Europe", ["latam"]), ("Award for students from Kenya", ["africa"]),
])
def test_regiao_so_quando_o_titulo_diz(titulo, esperado):
    assert oficial.regioes(titulo) == esperado


def test_robo_adota_prazo_novo_e_guarda(tmp_path):
    web = {"https://x.org/grant": "<p>Deadline: February 1, 2027. We give $5,000.</p>"}
    roda = mundo(tmp_path, web, [MAO])
    assert roda([], HOJE)["opportunities"][0]["deadline"] == "2027-02-01"
    web["https://x.org/grant"] = "<p>Applications are open. Deadline: March 15, 2027. We give $5,000.</p>"      # prorrogou
    r = roda([], date(2026, 12, 30))
    assert (r["opportunities"][0]["deadline"], r["opportunities"][0]["renewed"]) == ("2027-03-15", True) and not r["graves"]
    r = roda([], date(2026, 12, 31))                        # no dia seguinte continua valendo
    assert r["opportunities"][0]["deadline"] == "2027-03-15"
    web["https://x.org/grant"] = "<p>Applications are closed.</p>"
    r = roda([], date(2027, 1, 2))
    assert r["total"] == 0 and r["graves"]


def test_edicao_do_ano_seguinte_volta_sozinha(tmp_path):
    web = {"https://x.org/grant": "Deadline: February 1, 2027. We give $5,000."}
    roda = mundo(tmp_path, web, [MAO])
    roda([], HOJE)
    assert roda([], date(2027, 2, 2))["total"] == 0
    web["https://x.org/grant"] = "Call 2028 is open. Deadline: February 1, 2028. We give $5,000."
    totais = [roda([], date(2027, 11, d))["total"] for d in range(1, 9)]
    assert totais[-1] == 1                                  # em até uma semana


@pytest.mark.parametrize("texto", [
    "Deadline: March 15, 2027. Deadline for referees: April 2, 2027. We give $5,000.",      # duas datas: não adivinha
    "Deadline: March 15, 2027. We give $3,000.",                                            # o valor mudou
    "Deadline: March 15, 2026. We give $5,000.",                                            # data passada
])
def test_na_duvida_nao_renova(tmp_path, texto):
    assert mundo(tmp_path, {"https://x.org/grant": texto}, [MAO])([], HOJE)["total"] == 0


def test_le_o_post_quando_o_feed_so_traz_o_resumo(tmp_path):
    post = '<article>Deadline: January 31, 2027. <a href="https://blueocean.org/apply">Official page</a></article>'
    web = {"https://feed.org/p": post, "https://blueocean.org/apply": "Blue Ocean Fellowship. Apply by 31 January 2027. A fully remote program with a stipend."}
    i = feeds.Item("Blue Ocean Fellowship 2027", "https://feed.org/p", HOJE, [], "Apply now [...]")
    [o] = mundo(tmp_path, web)([(i, {"nome": "Feed", "idioma": "en"})], HOJE)["opportunities"]
    assert (o["deadline"], o["place"], o["where"], o["from"]) == ("2027-01-31", "home", "check", [])


def test_post_recusado_so_e_lido_tres_vezes(tmp_path):
    lidos = []
    post = '<article>Deadline: January 31, 2027. <a href="https://blueocean.org/apply">Official page</a></article>'
    roda = mundo(tmp_path, {"https://feed.org/p": post, "https://blueocean.org/apply": "Outra coisa"})
    i = feeds.Item("Blue Ocean Fellowship 2027", "https://feed.org/p", HOJE, [], "Apply now. Deadline: January 31, 2027.")
    for d in range(1, 6):
        roda([(i, {"nome": "Feed", "idioma": "en"})], date(2027, 1, d))
        lidos.append(json.loads((tmp_path / "data/global_estado.json").read_text("utf-8"))["recusados"]["https://feed.org/p"]["vezes"])
    assert lidos == [1, 2, 3, 3, 3]


def test_fonte_so_global_nao_entra_no_portugues(pasta):
    (pasta / "fontes.toml").write_text('[[fonte]]\nnome="A"\nfeed="https://a.org/f"\nidioma="en"\nso_global=true\n')
    r = cli.atualizar(pasta, HOJE, lambda u: rss({"t": "Global Youth Fellowship 2027", "x": "Apply. Deadline: January 20, 2027."}))
    assert not [o for o in r["oportunidades"] if o["fonte"] == "A"] and r["fontes"][0]["ok"]


def test_relatorio_so_quando_precisa_de_gente():
    bom = {"fontes": [{"nome": "A", "ok": True}], "global": {"graves": []}}
    assert cli.relatorio(bom) == ""
    assert "Fonte fora do ar: B" in cli.relatorio({"fontes": [{"nome": "B", "ok": False, "erro": "TimeoutError"}], "global": {"graves": []}})


def test_todo_item_diz_onde_acontece():
    for o in json.loads((RAIZ / "data/global.json").read_text("utf-8")):
        assert o["place"] in {"home", "trip", "move"} and set(o.get("from", [])) <= set(oficial.REGIOES)
        assert (o["where"] == "some") or not o.get("from"), o["id"]


@pytest.mark.parametrize("bruto,limpo", [
    ("Award for Storytelling (US$5,000 cash prize) in Africa", "Award for Storytelling in Africa"),
    ("FULLY FUNDED PHD STUDENTSHIP AT UNIVERSITY COLLEGE LONDON", "Fully Funded PhD Studentship at University College London"),
    ("UNESCO Prize 2027", "UNESCO Prize 2027"),
])
def test_titulo_limpo(bruto, limpo):
    assert oficial._titulo(bruto) == limpo
