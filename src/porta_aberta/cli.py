"""porta-aberta atualizar: lê as fontes e refaz os dados do site."""
from __future__ import annotations

import argparse
import json
import sys
import tomllib
from collections.abc import Callable
from datetime import date
from pathlib import Path

from . import base, feeds, oficial, paginas


def atualizar(raiz: Path, hoje: date | None = None, baixar: Callable[[str], bytes] = feeds.baixar, pausa: float = 0.6) -> dict:
    hoje = hoje or base.hoje_brasilia()
    fontes = tomllib.loads((raiz / "fontes.toml").read_text("utf-8"))["fonte"]
    antigo = raiz / "data/coletadas.json"
    antigas = json.loads(antigo.read_text("utf-8")) if antigo.exists() else []
    novas, situacao, itens = [], [], []
    for f in fontes:
        try:
            lidos = feeds.ler(baixar(f["feed"]))
            ok = [o for o in (base.converter(i, f, hoje) for i in lidos) if o]
            novas += ok
            itens += [(i, f) for i in lidos]
            situacao.append({"nome": f["nome"], "ok": bool(lidos), "lidos": len(lidos), "aproveitados": len(ok)})
        except Exception as e:  # uma fonte fora do ar não derruba as outras
            situacao.append({"nome": f["nome"], "ok": False, "lidos": 0, "aproveitados": 0, "erro": type(e).__name__})
    auto, entraram, sairam = base.juntar(antigas, novas, hoje)
    base.detalhar(auto, hoje, lambda u: paginas.abrir(u, baixar, pausa))
    fixas = base.curadas(raiz / "data/curadas.json", hoje)
    pub = base.gravar(raiz, auto, fixas, {"atualizado": base.agora(), "dia": hoje.isoformat(), "novas": entraram, "encerradas": sairam, "fontes": situacao})
    if (raiz / "data/global.json").exists():
        pub["global"] = oficial.atualizar(raiz, itens, hoje, baixar, pausa)
    return pub


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="porta-aberta")
    p.add_argument("comando", choices=["atualizar"])
    p.add_argument("--raiz", type=Path, default=Path.cwd())
    a = p.parse_args(argv)
    r = atualizar(a.raiz)
    for f in r["fontes"]:
        print(f"{'ok ' if f['ok'] else 'ERRO'} {f['nome']}: {f['lidos']} lidos, {f['aproveitados']} aproveitados {f.get('erro', '')}")
    print(f"{r['total']} abertas, {r['novas']} novas, {r['encerradas']} encerradas")
    if g := r.get("global"):
        print(f"versão em inglês: {g['total']} confirmadas na página oficial, {sum(o['how'] == 'robot' for o in g['opportunities'])} achadas pelo robô")
        for a in g["avisos"]:
            print("  revisar:", a)
    return 0 if any(f["ok"] for f in r["fontes"]) else 1


if __name__ == "__main__":
    sys.exit(main())
