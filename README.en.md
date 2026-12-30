# Porta Aberta ("Open Door")

[![daily update](https://github.com/tavarestn/porta-aberta/actions/workflows/diario.yml/badge.svg)](https://github.com/tavarestn/porta-aberta/actions/workflows/diario.yml)

**Programs that pay you, wherever you live. The ones you can do from home come first. Every listing is confirmed on its official page, and checked again every day.**

### ➜ [Open the English site](https://tavarestn.github.io/porta-aberta/en/)

There is also a [Portuguese site](https://tavarestn.github.io/porta-aberta/) with scholarships, free courses, bootcamps and internships for students in Brazil. [Versão em português](README.md)

Free, no sign-up, no ads. Saved items and your region stay in your browser.

Links keep the filters, so you can share a ready-made list: [from home, for Africa](https://tavarestn.github.io/porta-aberta/en/#place=home&from=africa), [prizes from home](https://tavarestn.github.io/porta-aberta/en/#kind=prize&place=home).

## What gets listed

Project grants, scholarships, fellowships, paid internships, travel grants and prizes. A program needs an official page that states what it pays and either a deadline or that it is open all year.

Each one is marked as **From home** (you do it where you live), **Paid trip** (a short trip they pay for) or **Move there**.

## How the check works

1. [`data/global.json`](data/global.json) is written by hand. Each entry carries the exact words for the deadline and the money (`evidence`).
2. Every morning GitHub Actions opens each official page and looks for those words. If they are gone, the listing goes offline the same day. If the page does not open for 7 days, it goes offline too.
3. The robot also looks for new programs. It reads five public RSS feeds, follows the official link in each post, and accepts the program only when the official page shows the same deadline, names the program and says what it pays. These listings are labeled "Found by the robot".
4. When a program extends its deadline or opens a new edition, the robot picks up the new date by itself. It only does this if the page still states the same money and shows a single future deadline.
5. If something needs a person, the robot opens an issue here and closes it when it is solved.
6. The date of the last check is on every card.

Pages are opened slowly, twice a day at most, and `robots.txt` is respected. Standard-library Python only, with automated tests.

## Limits

- A confirmed deadline is not a confirmed match. Read the country, age and degree rules on the official page.
- Listings found by the robot have less detail, because no person has read them yet.
- Some official sites block robots. Those programs are not listed, even when they are real.

## Help

[Suggest a program](https://github.com/tavarestn/porta-aberta/issues/new?template=suggest.yml) with its official link, or read [how to contribute](CONTRIBUTING.md).

Code: MIT. Hand-made lists: CC BY 4.0. City list: [municipios-brasileiros](https://github.com/kelvins/municipios-brasileiros) (MIT), from IBGE data.
