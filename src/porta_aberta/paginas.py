"""Abre a página de um item com educação: respeita o robots.txt, se identifica e vai devagar."""
from __future__ import annotations

import re
import time
import urllib.robotparser
from urllib.parse import urljoin, urlsplit

from . import feeds

_ROBOS: dict[str, urllib.robotparser.RobotFileParser | None] = {}


def permitido(url: str, baixar=feeds.baixar) -> bool:
    base = "https://" + urlsplit(url).netloc
    if base not in _ROBOS:
        rp = urllib.robotparser.RobotFileParser()
        try:
            rp.parse(baixar(base + "/robots.txt").decode("utf-8", "replace").splitlines())
            _ROBOS[base] = rp
        except Exception:
            _ROBOS[base] = None     # sem robots.txt: segue o padrão da web, que é permitir
    rp = _ROBOS[base]
    return True if rp is None else rp.can_fetch("PortaAberta", url)


def abrir(url: str, baixar=feeds.baixar, pausa: float = 0.6) -> str | None:
    """HTML da página, ou None se não deu ou se o site não quer robôs ali."""
    try:
        if not permitido(url, baixar):
            return None
        time.sleep(pausa)
        return baixar(url).decode("utf-8", "replace")
    except Exception:
        return None


def miolo(h: str) -> str:
    m = re.search(r"(?is)<article\b.*?</article>", h) or re.search(r"(?is)<main\b.*?</main>", h)
    return m[0] if m else h


def tabela(h: str) -> list[tuple[str, str]]:
    linhas = []
    for tr in re.findall(r"(?is)<tr\b.*?</tr>", h):
        c = [feeds.limpar(x) for x in re.findall(r"(?is)<t[dh]\b[^>]*>(.*?)</t[dh]>", tr)]
        if len(c) >= 2 and c[0]:
            linhas.append((c[0], " ".join(c[1:])))
    return linhas


def links(h: str, base: str) -> list[tuple[str, str]]:
    return [(urljoin(base, a), feeds.limpar(t)) for a, t in re.findall(r"(?is)<a\b[^>]*?href=[\"']([^\"'#]+)[\"'][^>]*>(.*?)</a>", h)]
