# Porta Aberta ("Open Door")

[![daily update](https://github.com/tavarestn/porta-aberta/actions/workflows/diario.yml/badge.svg)](https://github.com/tavarestn/porta-aberta/actions/workflows/diario.yml)

**Programs around the world that pay for projects or sponsor students and other people. Every listing is confirmed on its official page, and checked again every day.**

### ➜ [Open the English site](https://tavarestn.github.io/porta-aberta/en/)

There is also a [Portuguese site](https://tavarestn.github.io/porta-aberta/) with scholarships, free courses, bootcamps and internships for students in Brazil. [Versão em português](README.md)

Free, no sign-up, no ads. Saved items stay in your browser.

## What gets listed

Project grants, scholarships, fellowships, paid internships, travel grants and prizes. A program needs an official page that states what it pays and either a deadline or that it is open all year.

## How the check works

1. [`data/global.json`](data/global.json) is written by hand. Each entry carries the exact words for the deadline and the money (`evidence`).
2. Every morning GitHub Actions opens each official page and looks for those words. If they are gone, the listing goes offline the same day. If the page does not open for 7 days, it goes offline too.
3. The robot also looks for new programs. It reads two public RSS feeds, follows the official link in each post, and accepts the program only when the official page shows the same deadline, names the program and says what it pays. These listings are labeled "Found by the robot".
4. The date of the last check is on every card.

Pages are opened slowly, once a day, and `robots.txt` is respected. Standard-library Python only, with automated tests.

## Limits

- A confirmed deadline is not a confirmed match. Read the country, age and degree rules on the official page.
- Listings found by the robot have less detail, because no person has read them yet.
- Some official sites block robots. Those programs are not listed, even when they are real.

## Help

[Suggest a program](https://github.com/tavarestn/porta-aberta/issues/new?template=suggest.yml) with its official link, or read [how to contribute](CONTRIBUTING.md).

Code: MIT. Hand-made lists: CC BY 4.0. City list: [municipios-brasileiros](https://github.com/kelvins/municipios-brasileiros) (MIT), from IBGE data.
