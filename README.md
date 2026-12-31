# Porta Aberta

[![atualização diária](https://github.com/tavarestn/porta-aberta/actions/workflows/diario.yml/badge.svg)](https://github.com/tavarestn/porta-aberta/actions/workflows/diario.yml) ![código MIT](https://img.shields.io/badge/c%C3%B3digo-MIT-0f2a1d) ![sem cadastro](https://img.shields.io/badge/sem-cadastro-b6f23a)

**Bolsas, cursos gratuitos, bootcamps, prêmios, intercâmbios e benefícios para qualquer estudante, num lugar só. A lista se atualiza sozinha todo dia.**

### ➜ [Abrir o site](https://tavarestn.github.io/porta-aberta/)

**Versão global, em inglês:** [programas que pagam projetos e estudos no mundo todo](https://tavarestn.github.io/porta-aberta/en/), cada um confirmado na página oficial. [README in English](README.en.md)

## Para quem é

Para quem estuda e perde prazo porque a informação está espalhada em dezenas de sites. Não tem cadastro, propaganda nem venda de curso. As oportunidades salvas ficam só no seu navegador.

## O que você encontra

| Tipo | Exemplos |
|---|---|
| Bolsas e estudar fora | graduação, mestrado, intercâmbio |
| Cursos e bootcamps | programação, dados, IA, cursos técnicos, com vaga gratuita |
| Prêmios e verba para projeto | concursos, hackathons, editais para pessoa física |
| Viagem e evento | conferências e encontros com ajuda para ir |
| Estágios e embaixadores | programas para universitários, com filtro por cidade e trabalho remoto |
| Benefícios | o que estudante usa de graça |

## Como funciona

1. Todo dia, às 5h17 e às 16h49 de Brasília (pode atrasar algumas horas), o GitHub lê os feeds públicos (RSS) listados em [`fontes.toml`](fontes.toml).
2. Regras simples separam o que é oportunidade, definem o tipo e procuram o prazo no texto.
3. O que venceu sai. O que não tem prazo sai depois de 45 dias.
4. Nos estágios, o robô abre a página da vaga uma única vez para saber a cidade e se é presencial, híbrido ou remoto. Ele respeita o `robots.txt`.
5. A lista feita à mão, em [`data/curadas.json`](data/curadas.json), entra junto.
6. O site é publicado de novo, e o [`feed.xml`](docs/feed.xml) também, para quem usa leitor de RSS.

Se uma fonte sai do ar, as outras continuam. O código tem testes automáticos e não depende de nada além do Python.

### A versão em inglês tem uma regra a mais

Só aparece o que o robô confirma **na página oficial**, todo dia:

- Os programas de [`data/global.json`](data/global.json) trazem o trecho exato do prazo e do valor. Se o trecho some da página, o programa sai do site no mesmo dia. Se a página fica 7 dias sem abrir, também sai.
- O robô procura programas novos sozinho: segue o link oficial que está no post da fonte e só aceita se a página oficial disser o mesmo prazo e falar do que paga.

## Limites

- O prazo é lido por um programa e pode estar errado. **Confirme no site oficial antes de se inscrever.**
- A cidade do estágio também é lida por um programa. Quando não dá para saber, aparece “veja no site”.
- As fontes em inglês trazem programas do mundo todo. Alguns têm regra de país.
- Guardamos título, link, data e prazo. O texto fica no site de quem escreveu.

## Ajude

[Sugira uma oportunidade](https://github.com/tavarestn/porta-aberta/issues/new?template=sugerir.yml) ou leia [como contribuir](CONTRIBUTING.md). Se o projeto ajudou você, uma estrela ajuda outras pessoas a achar.

## Fontes

Obrigado a quem faz o trabalho de achar e explicar: [Casa do Dev](https://casado.dev), [Partiu Intercâmbio](https://partiuintercambio.org), [Estudar Fora](https://www.estudarfora.org.br), [Agência Brasil](https://agenciabrasil.ebc.com.br), [Opportunities for Youth](https://opportunitiesforyouth.org) e [Opportunity Desk](https://opportunitydesk.org). O projeto é independente e não tem ligação com elas.

Código sob licença MIT. As listas feitas à mão, em `data/curadas.json` e `data/global.json`, sob CC BY 4.0. A lista de municípios vem de [municipios-brasileiros](https://github.com/kelvins/municipios-brasileiros) (MIT), com dados do IBGE.
