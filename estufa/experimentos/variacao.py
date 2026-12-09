"""
============================================================================
 PEL220 - Estufa: a variação ENTRE execuções do E1, do E2 e do E4 (docs/experimentos.md)
----------------------------------------------------------------------------
 Cada execução do latencia.sh dá uma mediana e um p95. Uma execução só não diz se
 o número se repete: aqui, várias execuções da mesma condição são comparadas.

   py estufa/experimentos/variacao.py exec-1 exec-2 exec-3 [tls ...]
   (o repetir.sh chama sozinho, com os rótulos que acabou de rodar)

 Lê latencia-<rótulo>.csv, comandos-<rótulo>.csv e seguranca-<rótulo>.txt em resultados/novas/
 (as rodadas novas) ou, se não estiverem lá, em resultados/ (as do artigo).
 Para cada execução: n, mediana e p95 do trecho ESP32 → broker, ESP32 → notificação do
 Orion e do comando (ida e volta). Entre as execuções: a média das medianas ± o desvio
 (amostral), a faixa (mín.–máx.) e o coeficiente de variação; e as medidas de todas as
 execuções juntas. Grava variacao.json na pasta da primeira execução e imprime as tabelas em Markdown.
 Só biblioteca padrão.
============================================================================
"""

import csv
import json
import math
import pathlib
import re
import statistics
import sys

BASE = pathlib.Path(__file__).resolve().parent / "resultados"


def pasta(rotulo):
    return BASE / "novas" if (BASE / "novas" / f"latencia-{rotulo}.csv").exists() else BASE


def pct(valores, q):
    v = sorted(valores)
    return v[min(len(v) - 1, max(0, math.ceil(q * len(v)) - 1))]   # o mesmo percentil do latencia.py


def coluna(arquivo, nome):
    with open(arquivo, newline="", encoding="utf-8") as f:
        return [float(linha[nome]) for linha in csv.DictReader(f) if linha.get(nome) not in (None, "")]


def entre(valores):
    """Média ± desvio amostral, faixa e coeficiente de variação de um número por execução."""
    m = statistics.mean(valores)
    d = statistics.stdev(valores) if len(valores) > 1 else 0.0
    return {"media": round(m, 1), "desvio": round(d, 1), "min": round(min(valores), 1), "max": round(max(valores), 1),
            "cv_pct": round(100 * d / m, 1) if m else None}


def br(x, casas=1):
    return f"{x:.{casas}f}".replace(".", ",")


rotulos = sys.argv[1:]
if not rotulos:
    sys.exit("Uso: variacao.py <rótulo> [<rótulo> ...]   (ex.: exec-1 exec-2 exec-3)")

TRECHOS = [("broker_ms", "ESP32 → broker entrega", "latencia"),
           ("notificacao_ms", "ESP32 → notificação do Orion", "latencia"),
           ("ida_e_volta_ms", "comando, ida e volta", "comandos")]
por_execucao, juntos = [], {t[0]: [] for t in TRECHOS}
for r in rotulos:
    linha = {"rotulo": r}
    RES = pasta(r)
    for campo, _, arq in TRECHOS:
        v = coluna(RES / f"{arq}-{r}.csv", campo)
        juntos[campo] += v
        linha[campo] = {"n": len(v), "mediana": round(statistics.median(v), 1), "p95": round(pct(v, 0.95), 1)}
    seg = RES / f"seguranca-{r}.txt"
    if seg.exists():
        m = re.search(r"(\d+) de (\d+) testes passaram", seg.read_text(encoding="utf-8"))
        linha["seguranca"] = f"{m.group(1)} de {m.group(2)}" if m else "não terminou"
    por_execucao.append(linha)

saida = {"execucoes": por_execucao, "entre_execucoes": {}, "todas_juntas": {}}
for campo, _, _ in TRECHOS:
    saida["entre_execucoes"][campo] = {
        "mediana": entre([e[campo]["mediana"] for e in por_execucao]),
        "p95": entre([e[campo]["p95"] for e in por_execucao])}
    v = juntos[campo]
    saida["todas_juntas"][campo] = {"n": len(v), "mediana": round(statistics.median(v), 1), "p95": round(pct(v, 0.95), 1)}
(pasta(rotulos[0]) / "variacao.json").write_text(json.dumps(saida, indent=2, ensure_ascii=False), encoding="utf-8")

# --- as tabelas, prontas para o docs/experimentos.md -------------------------------
print(f"### {len(rotulos)} execuções: {', '.join(rotulos)}\n")
tem_seg = any("seguranca" in e for e in por_execucao)
print("| Execução | n medidas | broker: mediana · p95 | notificação: mediana · p95 | n comandos | comando: mediana · p95 |"
      + (" segurança |" if tem_seg else ""))
print("|---|---|---|---|---|---|" + ("---|" if tem_seg else ""))
for e in por_execucao:
    b, nt, c = e["broker_ms"], e["notificacao_ms"], e["ida_e_volta_ms"]
    print(f"| {e['rotulo']} | {nt['n']} | {br(b['mediana'])} · {br(b['p95'])} ms | {br(nt['mediana'], 0)} · {br(nt['p95'], 0)} ms"
          f" | {c['n']} | {br(c['mediana'], 0)} · {br(c['p95'], 0)} ms |" + (f" {e.get('seguranca', '—')} |" if tem_seg else ""))
print("\n| Trecho | mediana entre execuções (média ± desvio; faixa; CV) | p95 entre execuções (média ± desvio; faixa; CV) | todas juntas: n, mediana, p95 |")
print("|---|---|---|---|")
for campo, nome, _ in TRECHOS:
    md, p9, tj = saida["entre_execucoes"][campo]["mediana"], saida["entre_execucoes"][campo]["p95"], saida["todas_juntas"][campo]
    print(f"| {nome} | {br(md['media'])} ± {br(md['desvio'])} ms; {br(md['min'])}–{br(md['max'])}; {br(md['cv_pct'])} %"
          f" | {br(p9['media'])} ± {br(p9['desvio'])} ms; {br(p9['min'])}–{br(p9['max'])}; {br(p9['cv_pct'])} %"
          f" | n = {tj['n']}; {br(tj['mediana'])} ms; {br(tj['p95'])} ms |")
print(f"\ngravado: {(pasta(rotulos[0]) / 'variacao.json').relative_to(BASE.parents[2]).as_posix()}")
