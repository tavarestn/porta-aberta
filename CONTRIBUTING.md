# Como ajudar

**Não sabe programar?** Abra uma [sugestão](https://github.com/tavarestn/porta-aberta/issues/new?template=sugerir.yml) com o link oficial. Já ajuda muito.

**Quer incluir direto?** Edite `data/curadas.json` e abra um pull request. Regras:

- link oficial, com `https`
- gratuita, sem taxa de inscrição
- escreva com as suas palavras: não copie o texto do site
- `prazo` no formato `AAAA-MM-DD`, ou `null` se for permanente
- `conferido` é o dia em que você viu a informação no site oficial, ou `null`

**Programa de fora, em inglês?** Edite `data/global.json`. Precisa ter `url` oficial e `evidence`: os trechos exatos da página com o prazo (ou "rolling") e com o que ela paga. Sem isso o robô não publica.

**English:** add the program to `data/global.json` with its official `url` and `evidence`, the exact words on that page for the deadline and the money. Write `gives` and `who` in your own words.

**Quer incluir uma fonte?** Ela precisa ter um feed RSS público. Acrescente em `fontes.toml`.

**Achou um erro de tipo ou de prazo?** As regras estão em `src/porta_aberta/regras.py` e `prazos.py`. Inclua um teste com o caso que falhou.

```bash
pip install -e ".[dev]"
pytest -q
porta-aberta atualizar
python -m http.server -d docs
```

Tem um site citado aqui e prefere não aparecer? Abra uma issue e nós retiramos.
