"""
Figura da Seção VI do artigo: distribuição acumulada (CDF) das latências.

  py estufa/experimentos/figuras.py [rotulo]        (padrão: normal)

Lê resultados/latencia-<rotulo>.csv, consulta-<rotulo>.csv e comandos-<rotulo>.csv e grava
resultados/figuras/cdf-<rotulo>.pdf (vetor, para o LaTeX) e .png. Largura de uma coluna (8 cm).
"""
import csv
import json
import pathlib
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker
import matplotlib.transforms

ROTULO = sys.argv[1] if len(sys.argv) > 1 else "normal"
_RES = pathlib.Path(__file__).resolve().parent / "resultados"     # o rótulo novo (novas/) ou o do artigo
PASTA = _RES / "novas" if (_RES / "novas" / f"resumo-{ROTULO}.json").exists() else _RES
TINTA, TINTA_2, GRADE = "#1f1f1f", "#6b6b6b", "#e4e4e4"
SERIES = [   # (nome, arquivo, coluna, cor, traço) — cores na ordem fixa da paleta categórica
    ("medida → notificação do Orion", "latencia", "notificacao_ms", "#257de0", "-"),
    ("medida → vista na consulta de 2 s", "consulta", "idade_ms", "#f47230", "--"),
    ("comando → confirmação", "comandos", "ida_e_volta_ms", "#00b894", ":"),
]
REQUISITOS = [(1000, "RNF1"), (2000, "RNF2")]


def coluna(arquivo, nome):
    with open(PASTA / f"{arquivo}-{ROTULO}.csv", encoding="utf-8") as f:
        linhas = [l for l in csv.DictReader(f) if l[nome] not in ("", "None")]
    if arquivo == "consulta":                  # a mesma medida aparece em várias consultas: vale a primeira
        with open(PASTA / f"latencia-{ROTULO}.csv", encoding="utf-8") as f:
            do_teste = {l["z_ms"] for l in csv.DictReader(f)}     # fora a medida de antes do começo
        primeira = {}
        for l in linhas:
            z = l["z_visto_ms"]
            if z not in do_teste:
                continue
            primeira[z] = min(primeira.get(z, float("inf")), float(l[nome]))
        return sorted(primeira.values())
    return sorted(float(l[nome]) for l in linhas)


def main():
    plt.rcParams.update({"font.family": "serif", "font.size": 7, "axes.edgecolor": TINTA_2,
                         "axes.labelcolor": TINTA, "xtick.color": TINTA_2, "ytick.color": TINTA_2})
    fig, ax = plt.subplots(figsize=(8 / 2.54, 5.0 / 2.54))
    for valor, texto in REQUISITOS:
        ax.axvline(valor, color=TINTA_2, lw=0.6, ls=(0, (1, 2)))
        ax.text(valor, 1.03, texto, color=TINTA_2, fontsize=5.6, va="bottom", ha="center",
                transform=matplotlib.transforms.blended_transform_factory(ax.transData, ax.transAxes))
    resumo = json.loads((PASTA / f"resumo-{ROTULO}.json").read_text(encoding="utf-8"))
    total = resumo["esp32_a_notificacao_do_orion"]["n"]
    for nome, arquivo, col, cor, traco in SERIES:
        xs = coluna(arquivo, col)
        ys = [(i + 1) / len(xs) for i in range(len(xs))]
        n = f"n = {len(xs)}" if arquivo != "consulta" else f"viu {len(xs)} de {total}"
        ax.step(xs, ys, where="post", color=cor, lw=1.4, ls=traco, label=f"{nome}; {n}")
    ax.set_xscale("log")
    marcas = [m for m in (10, 30, 100, 300, 1000, 3000) if ax.get_xlim()[0] <= m <= ax.get_xlim()[1]]
    ax.set_xticks(marcas, [f"{m:g}" for m in marcas])
    ax.xaxis.set_minor_formatter(matplotlib.ticker.NullFormatter())
    ax.set_xlabel("latência (ms, escala log)")
    ax.set_ylabel("fração acumulada")
    ax.set_ylim(0, 1.02)
    ax.grid(True, which="major", color=GRADE, lw=0.5)
    ax.spines[["top", "right"]].set_visible(False)
    ax.legend(loc="upper left", bbox_to_anchor=(-0.02, -0.40), fontsize=5.6, frameon=False, handlelength=2.6)
    fig.tight_layout(pad=0.3)
    destino = PASTA / "figuras"
    destino.mkdir(exist_ok=True)
    for ext in ("pdf", "png"):
        fig.savefig(destino / f"cdf-{ROTULO}.{ext}", dpi=300, bbox_inches="tight", pad_inches=0.02)
    print(f"gravado em {destino / f'cdf-{ROTULO}'}.pdf e .png")


if __name__ == "__main__":
    main()
