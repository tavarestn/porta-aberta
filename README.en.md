# Porta Aberta ("Open Door")

**Scholarships, free courses, bootcamps, prizes, exchange programmes and student benefits in one place. The list updates itself every day.**

### ➜ [Open the site](https://tavarestn.github.io/porta-aberta/) (interface in Portuguese)

[Versão em português](README.md)

Made for students in Brazil who miss deadlines because the information is scattered across dozens of sites. No sign-up, no ads, nothing to buy. Saved items stay in your browser.

## How it works

1. Every day, GitHub Actions reads the public RSS feeds listed in [`fontes.toml`](fontes.toml).
2. Plain, readable rules decide what is an opportunity, its type and level, and look for the deadline in Portuguese or English text.
3. Expired items leave the list. Items with no deadline leave after 45 days.
4. A hand-made list in [`data/curadas.json`](data/curadas.json) is merged in.
5. The static site and an RSS feed are rebuilt.

One source going down does not stop the others. Standard-library Python only, with 34 automated tests.

## Limits

- Deadlines are read by a program and can be wrong. Always confirm on the official site.
- English-language sources list worldwide programmes, and some have country rules.
- We store the title, link, date and deadline. The text stays with whoever wrote it.

[Suggest an opportunity](https://github.com/tavarestn/porta-aberta/issues/new?template=sugerir.yml) · [Contributing](CONTRIBUTING.md) · Code: MIT · Curated list: CC BY 4.0
