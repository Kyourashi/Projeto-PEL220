"""
Figuras do artigo. Os gráficos (2 a 4) seguem o estilo do Origin; a arquitetura é um diagrama.

  py artigo/figuras/gerar_figuras.py            (da raiz do repositório, com a pilha no ar para 2 e 3)

  1. arquitetura.pdf    a figura da Seção III (duas colunas, ~15 cm): três camadas e o papel de cada bloco
  2. gemeo-previsao.pdf a Seção V (uma coluna, 8 cm): a previsão feita 1 h antes contra a medida
  3. cdf-normal.pdf     a Seção VI (uma coluna, 8 cm): a latência da medida e do comando (E1 e E2)
  4. falha-forcada.pdf  a Seção VI (uma coluna, 8 cm): o E5, relé × colateral nas fases A, B e C

As figuras 2 e 3 leem o histórico do Cygnus no MySQL (contêiner db-mysql), como os scripts de
estufa/experimentos/. Cada uma é gravada em .pdf (vetor, para o LaTeX) e .png (para conferir).
"""
import json
import pathlib
import subprocess
import sys
from bisect import bisect_right
from datetime import datetime, timezone

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

AQUI = pathlib.Path(__file__).resolve().parent
RAIZ = AQUI.parents[1]
TINTA, TINTA_2, GRADE = "#1f1f1f", "#6b6b6b", "#e4e4e4"
AZUL, LARANJA, VERDE, ROXO, VERMELHO = "#257de0", "#f47230", "#00b894", "#8e5bd0", "#d63a3a"
TAB_ESP = "urn_ngsi-ld_Device_ESP32-001_Device"
TAB_GEMEO = "urn_ngsi-ld_DigitalTwin_Estufa-001_DigitalTwin"
CM = 1 / 2.54

plt.rcParams.update({"font.family": "serif", "font.size": 7, "axes.edgecolor": TINTA_2,
                     "axes.labelcolor": TINTA, "xtick.color": TINTA_2, "ytick.color": TINTA_2,
                     "pdf.fonttype": 42})


def gravar(fig, nome):
    for ext in ("pdf", "png"):
        fig.savefig(AQUI / f"{nome}.{ext}", dpi=300, bbox_inches="tight", pad_inches=0.02)
    plt.close(fig)
    print(f"gravado: artigo/figuras/{nome}.pdf e .png")


def consulta(sql):
    saida = subprocess.run(
        ["docker", "exec", "db-mysql", "mysql", "-uroot", "-p123", "-N", "-B", "-e", "USE estufa; " + sql],
        capture_output=True, text=True, encoding="utf-8", check=True).stdout
    return [linha.split("\t") for linha in saida.splitlines() if linha]


def instante(texto):
    formato = "%Y-%m-%d %H:%M:%S.%f" if "." in texto else "%Y-%m-%d %H:%M:%S"
    return datetime.strptime(texto.strip(), formato).replace(tzinfo=timezone.utc).timestamp()


def serie(tabela, atributo, desde=None, ate=None):
    filtro = f" AND recvTime >= '{desde}'" if desde else ""
    filtro += f" AND recvTime <= '{ate}'" if ate else ""
    linhas = consulta(f"SELECT recvTime, attrValue FROM `{tabela}` WHERE attrName='{atributo}'{filtro} ORDER BY recvTime")
    return [(instante(a), v) for a, v in linhas if v not in ("null", "")]


# --------------------------------------------------------------------------- 1. arquitetura
def caixa(ax, x, y, w, h, titulo, texto="", cor=AZUL):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=0.8",
                                fc="white", ec=cor, lw=0.9))
    ax.text(x + w / 2, y + h - 0.9, titulo, ha="center", va="top", fontsize=6.0, weight="bold", color=TINTA)
    ax.text(x + w / 2, y + h - 3.4, texto, ha="center", va="top", fontsize=4.8, color=TINTA_2, linespacing=1.3)


def seta(ax, a, b, texto="", tracejada=False, cor=TINTA, onde="cima", curva=0.0):
    ax.annotate("", xy=b, xytext=a, arrowprops=dict(
        arrowstyle="-|>", color=cor, lw=0.8, ls=(0, (3, 2)) if tracejada else "-", mutation_scale=7,
        shrinkA=0, shrinkB=0, connectionstyle=f"arc3,rad={curva}"))
    if texto:
        mx, my = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
        pos = {"cima": (mx, my + 0.6, "center", "bottom"), "baixo": (mx, my - 0.6, "center", "top"),
               "direita": (mx + 0.8, my, "left", "center")}[onde]
        ax.text(pos[0], pos[1], texto, ha=pos[2], va=pos[3], fontsize=4.8, color=cor, style="italic")


def faixa(ax, x, w, titulo, papel, cor):
    ax.add_patch(FancyBboxPatch((x, 0), w, 46, boxstyle="round,pad=0,rounding_size=1.2",
                                fc=cor, ec="none", alpha=0.10))
    ax.text(x + w / 2, 45, titulo, ha="center", va="top", fontsize=6.8, weight="bold", color=TINTA)
    ax.text(x + w / 2, 42.2, papel, ha="center", va="top", fontsize=5.0, color=TINTA_2, style="italic")


def arquitetura():
    fig, ax = plt.subplots(figsize=(16 * CM, 6.9 * CM))
    ax.set_xlim(0, 110)
    ax.set_ylim(0, 46)
    ax.axis("off")

    faixa(ax, 0, 24, "Borda · nó ESP32-001", "protege sem a rede", VERDE)
    faixa(ax, 27, 56, "Plataforma FIWARE (Docker)", "integra, guarda e mostra; não decide", AZUL)
    faixa(ax, 86, 24, "Névoa · gêmeo digital", "estima, prevê e antecipa", ROXO)

    # borda: os sensores entram, os relés saem
    caixa(ax, 1.5, 27.5, 20, 11.5, "Sensores",
          "DHT22 · solo · luz (2×)\nultrassom · vazão\ncolaterais: rotação,\ncorrente e pressão", cor=VERDE)
    caixa(ax, 1.5, 14, 20, 10.5, "ESP32 (simulada)",
          "histerese (4 acionadores)\nproteção da bomba\nconfere relé × colateral", cor=VERDE)
    caixa(ax, 1.5, 2, 20, 8.5, "4 relés", "ventilador · bomba\nlâmpadas · nebulização", cor=VERDE)
    seta(ax, (11.5, 27.5), (11.5, 24.5))
    seta(ax, (11.5, 14), (11.5, 10.5))

    # plataforma: três colunas (MQTT, tradução, contexto) e o histórico embaixo
    col = {"mqtt": 29, "iota": 47, "orion": 66}
    larg = 14.5
    caixa(ax, col["mqtt"], 15.5, larg, 10, "Mosquitto 2.0", "MQTT 8883, TLS\nsenha + ACL\npor usuário")
    caixa(ax, col["iota"], 15.5, larg, 10, "IoT Agent 3.7", "JSON\nMQTT → NGSI-v2\ne volta")
    caixa(ax, col["orion"], 15.5, larg, 10, "Orion 4.1", "contexto atual\n(o agora)\ntenant estufa")
    caixa(ax, col["mqtt"], 29.5, larg, 8.5, "Telas 3D e SVG", "consulta a cada 2 s\ndiagrama ao vivo")
    caixa(ax, col["orion"], 29.5, larg, 8.5, "Clima externo", "Open-Meteo\ndado real de fora")
    caixa(ax, col["orion"], 2, larg, 8.5, "Cygnus 3.11", "uma subscrição\ngrava o histórico")
    caixa(ax, col["iota"], 2, larg, 8.5, "MySQL 8.0", "histórico\n(o passado)")
    caixa(ax, col["mqtt"], 2, larg, 8.5, "Grafana 10.4", "painel de três\nperguntas")

    ida, volta = 21.8, 18.4                          # alturas da medida (sólida) e do comando (tracejada)
    seta(ax, (21.5, ida), (col["mqtt"], ida), "medida")
    seta(ax, (col["mqtt"], volta), (21.5, volta), "comando", tracejada=True, cor=LARANJA, onde="baixo")
    seta(ax, (col["mqtt"] + larg, ida), (col["iota"], ida))
    seta(ax, (col["iota"], volta), (col["mqtt"] + larg, volta), tracejada=True, cor=LARANJA)
    seta(ax, (col["iota"] + larg, ida), (col["orion"], ida))
    seta(ax, (col["orion"], volta), (col["iota"] + larg, volta), tracejada=True, cor=LARANJA)
    seta(ax, (col["orion"] + larg / 2, 29.5), (col["orion"] + larg / 2, 25.5))
    seta(ax, (col["orion"] + larg / 2, 15.5), (col["orion"] + larg / 2, 10.5), "subscrição", onde="direita")
    seta(ax, (col["orion"], 6.2), (col["iota"] + larg, 6.2))
    seta(ax, (col["iota"], 6.2), (col["mqtt"] + larg, 6.2))
    seta(ax, (col["orion"] + 1.5, 25.5), (col["mqtt"] + larg, 33.5), "GET", onde="cima", curva=0.12)

    # névoa: o gêmeo recebe cada medida e devolve estado e comandos
    caixa(ax, 88, 12, 20, 15.5, "Gêmeo digital",
          "2 filtros de Kalman\nmodelo térmico + água\nprevisão de 1 h e 24 h\nanomalias\ncomandos antecipados",
          cor=ROXO)
    seta(ax, (col["orion"] + larg, ida), (88, ida), "subscrição")
    seta(ax, (88, volta), (col["orion"] + larg, volta), "PATCH", tracejada=True, cor=LARANJA, onde="baixo")

    ax.plot([88, 92], [4.2, 4.2], color=TINTA, lw=0.8)
    ax.text(92.6, 4.2, "medida e dados", fontsize=4.8, va="center", color=TINTA_2)
    ax.plot([88, 92], [1.8, 1.8], color=LARANJA, lw=0.8, ls=(0, (3, 2)))
    ax.text(92.6, 1.8, "comando e decisão", fontsize=4.8, va="center", color=TINTA_2)
    gravar(fig, "arquitetura")



# --------------------------------------------------------------------------- estilo dos gráficos (como o Origin)
# Moldura fechada nos quatro lados, marcas para dentro com subdivisões, sem grade, Arial,
# linhas grossas em cores puras e a legenda numa caixa dentro do gráfico.
ORIGIN = {
    "font.family": "sans-serif", "font.sans-serif": ["Arial", "Liberation Sans", "DejaVu Sans"],
    "font.size": 8, "axes.labelsize": 9, "axes.linewidth": 1.0, "axes.edgecolor": "black",
    "axes.labelcolor": "black", "axes.grid": False, "axes.spines.top": True, "axes.spines.right": True,
    "xtick.color": "black", "ytick.color": "black", "xtick.labelsize": 8, "ytick.labelsize": 8,
    "xtick.direction": "in", "ytick.direction": "in", "xtick.top": True, "ytick.right": True,
    "xtick.minor.visible": True, "ytick.minor.visible": True,
    "xtick.major.size": 4, "ytick.major.size": 4, "xtick.minor.size": 2, "ytick.minor.size": 2,
    "xtick.major.width": 1.0, "ytick.major.width": 1.0, "xtick.minor.width": 0.8, "ytick.minor.width": 0.8,
    "legend.frameon": True, "legend.edgecolor": "black", "legend.fancybox": False, "legend.framealpha": 1.0,
    "legend.fontsize": 7, "legend.borderpad": 0.4, "legend.handlelength": 2.4,
    "lines.linewidth": 1.5, "pdf.fonttype": 42, "mathtext.default": "regular",
}
PRETO, VERM, AZ, VERDE_O, MAGENTA, CINZA = "black", "#E00000", "#0000E0", "#008000", "#C000C0", "#808080"
TAMANHO = (8.0 * CM, 6.0 * CM)                      # uma coluna do artigo, proporção 4:3


def moldura(ax):
    """Garante a moldura preta nos quatro lados (o Origin não abre a caixa)."""
    for lado in ax.spines.values():
        lado.set_visible(True)
        lado.set_color("black")
        lado.set_linewidth(1.0)


# --------------------------------------------------------------------------- 2. gêmeo × medida
def trecho_normal(tempos, n):
    """O último trecho contínuo em tempo normal (4 a 6,5 s entre medidas) com pelo menos n medidas."""
    fim = len(tempos) - 1
    while fim > n:
        ini = fim
        while ini > 0 and 4.0 <= tempos[ini] - tempos[ini - 1] <= 6.5:
            ini -= 1
        if fim - ini >= n:
            return fim - n + 1, fim
        fim = ini - 1
    raise SystemExit("não achei um trecho contínuo em tempo normal; deixe a pilha no ar no modo normal")


DADOS = AQUI.parent / "dados"
# O trecho da Figura 4 termina antes deste instante (UTC), para a figura não mudar a cada execução.
# Para usar o trecho mais recente do histórico: GEMEO_ATE= (vazio) na linha de comando.
GEMEO_ATE = "2026-12-08 14:39:00"


def gravar_csv(nome, cabecalho, linhas):
    import csv
    DADOS.mkdir(exist_ok=True)
    with open(DADOS / nome, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(cabecalho)
        w.writerows(linhas)
    print(f"gravado: artigo/dados/{nome} ({len(linhas)} linhas)")


def gemeo_previsao(dias=2):
    import os
    n = dias * 240                                   # 240 medidas = 24 h simuladas (6 min cada)
    ate_fixo = os.getenv("GEMEO_ATE", GEMEO_ATE)
    limite = instante(ate_fixo) if ate_fixo else float("inf")
    med = []
    for t, v in serie(TAB_ESP, "temperature"):      # a mesma medida às vezes chega duas vezes, a 0,1 s
        if t > limite:
            break
        if not med or t - med[-1][0] > 1.0:
            med.append((t, float(v)))
    tempos = [t for t, _ in med]
    ini, fim = trecho_normal(tempos, n)
    t0, t1 = tempos[ini], tempos[fim]
    desde = datetime.fromtimestamp(t0 - 2, timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    ate = datetime.fromtimestamp(t1 + 2, timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    prev = [(t, float(v)) for t, v in serie(TAB_GEMEO, "temperatureForecastedForNow", desde, ate)]
    fora = [(t, float(v)) for t, v in serie("urn_ngsi-ld_WeatherObserved_FEI_WeatherObserved", "temperature")]
    tf = [t for t, _ in fora]

    def h(t):                                        # horas simuladas desde o começo do trecho
        return (t - t0) / 5.0 * 0.1                  # 5 s reais = 6 min = 0,1 h

    with plt.rc_context(ORIGIN):
        fig, ax = plt.subplots(figsize=TAMANHO)
        for limite in (18, 23):
            ax.axhline(limite, color=CINZA, lw=0.8, ls=(0, (4, 2)))
        ax.text(h(t1) - 0.5, 23.25, "faixa da alface", fontsize=6.5, color=CINZA, ha="right", va="bottom")
        ax.plot([h(t) for t, _ in med[ini:fim + 1]], [v for _, v in med[ini:fim + 1]],
                color=PRETO, lw=1.5, label="Medida (DHT22)")
        ax.plot([h(t) for t, _ in prev], [v for _, v in prev], color=VERM, lw=1.2, ls=(0, (3, 1.5)),
                label="Prevista 1 h antes (gêmeo)")
        if fora:
            xs = [h(t) for t in tempos[ini:fim + 1]]
            ys = [fora[max(0, bisect_right(tf, t) - 1)][1] for t in tempos[ini:fim + 1]]
            ax.plot(xs, ys, color=AZ, lw=1.2, ls=(0, (1, 1.2)), label="Externa (Open-Meteo)")
        ax.set_xlabel("Tempo simulado (h)")
        ax.set_ylabel("Temperatura do ar (°C)")
        ax.set_xlim(0, 48)
        ax.set_xticks(range(0, 49, 12))
        ax.set_ylim(15, 35)
        ax.set_yticks(range(15, 36, 5))
        ax.legend(loc="lower right", ncol=1, fontsize=6.5)
        moldura(ax)
        fig.tight_layout(pad=0.3)
        gravar(fig, "gemeo-previsao")
    erros = [abs(v - med[min(fim, max(ini, bisect_right(tempos, t + 0.5) - 1))][1]) for t, v in prev]
    prevista = {min(fim, max(ini, bisect_right(tempos, t + 0.5) - 1)): v for t, v in prev}
    linhas = []
    for k in range(ini, fim + 1):
        t = tempos[k]
        externa = fora[max(0, bisect_right(tf, t) - 1)][1] if fora else ""
        p = prevista.get(k, "")
        linhas.append([datetime.fromtimestamp(t, timezone.utc).strftime("%Y-%m-%d %H:%M:%S.%f")[:-3],
                       f"{h(t):.2f}", f"{med[k][1]:.2f}", f"{p:.2f}" if p != "" else "",
                       f"{abs(p - med[k][1]):.2f}" if p != "" else "", externa])
    gravar_csv("fig4-gemeo-previsao.csv",
               ["instante_utc", "tempo_simulado_h", "temperatura_medida_C", "temperatura_prevista_1h_antes_C",
                "erro_absoluto_C", "temperatura_externa_C"], linhas)
    print(f"  trecho: {datetime.fromtimestamp(t0, timezone.utc):%Y-%m-%d %H:%M} a "
          f"{datetime.fromtimestamp(t1, timezone.utc):%H:%M} UTC, {fim - ini + 1} medidas; "
          f"erro médio da previsão no trecho = {sum(erros) / len(erros):.2f} °C (n = {len(erros)})")


# --------------------------------------------------------------------------- 3. CDF da latência (E1 e E2)
def cdf_latencia(rotulo="normal"):
    """A mesma conta de estufa/experimentos/figuras.py, no estilo do Origin."""
    import csv
    pasta = RAIZ / "estufa/experimentos/resultados"

    def ler(arquivo):
        with open(pasta / f"{arquivo}-{rotulo}.csv", encoding="utf-8") as f:
            return list(csv.DictReader(f))

    lat = ler("latencia")
    notif = sorted(float(l["notificacao_ms"]) for l in lat if l["notificacao_ms"] not in ("", "None"))
    do_teste = {l["z_ms"] for l in lat}
    primeira = {}                                    # a mesma medida aparece em várias consultas: vale a primeira
    for l in ler("consulta"):
        if l["z_visto_ms"] in do_teste and l["idade_ms"] not in ("", "None"):
            primeira[l["z_visto_ms"]] = min(primeira.get(l["z_visto_ms"], float("inf")), float(l["idade_ms"]))
    consulta_ms = sorted(primeira.values())
    comandos = sorted(float(l["ida_e_volta_ms"]) for l in ler("comandos") if l["ida_e_volta_ms"] not in ("", "None"))

    with plt.rc_context(ORIGIN):
        fig, ax = plt.subplots(figsize=TAMANHO)
        for valor, texto in ((1000, "RNF1"), (2000, "RNF2")):
            ax.axvline(valor, color=CINZA, lw=0.8, ls=(0, (4, 2)))
            ax.text(valor * 0.93, 0.04, texto, rotation=90, fontsize=6.5, color=CINZA, ha="right", va="bottom")
        series = [(notif, f"Medida → notificação (n = {len(notif)})", PRETO, "-"),
                  (consulta_ms, f"Medida → consulta de 2 s ({len(consulta_ms)} de {len(notif)})", VERM, (0, (4, 1.5))),
                  (comandos, f"Comando → confirmação (n = {len(comandos)})", AZ, (0, (4, 1.5, 1, 1.5)))]
        for xs, nome, cor, traco in series:
            ys = [(i + 1) / len(xs) for i in range(len(xs))]
            ax.step(xs, ys, where="post", color=cor, lw=1.5, ls=traco, label=nome)
        ax.set_xscale("log")
        ax.set_xlim(10, 4000)
        ax.set_ylim(0, 1.45)
        ax.set_yticks([0, 0.2, 0.4, 0.6, 0.8, 1.0])
        ax.set_yticklabels(["0,0", "0,2", "0,4", "0,6", "0,8", "1,0"])
        ax.set_xticks([10, 100, 1000])
        ax.set_xticklabels(["10", "100", "1000"])
        ax.set_xlabel("Latência (ms)")
        ax.set_ylabel("Fração acumulada")
        ax.legend(loc="upper left", fontsize=6.3)
        moldura(ax)
        fig.tight_layout(pad=0.3)
        gravar(fig, f"cdf-{rotulo}")


# --------------------------------------------------------------------------- 4. falha forçada (E5)
def falha_forcada():
    resultado = json.loads((RAIZ / "estufa/experimentos/resultados/falhas.json").read_text(encoding="utf-8"))
    fases = resultado["fases"]
    ordem = ["A_sem_falha", "B_cargas_travadas", "C_consertadas"]
    ordem = [f for f in ordem if f in fases] or list(fases)
    inicio, fim = fases[ordem[0]]["inicio_utc"], fases[ordem[-1]]["fim_utc"]
    t0 = instante(inicio)
    fator = resultado.get("fator", 20.0)

    def h(t):                                        # horas simuladas desde o começo da fase A
        return (t - t0) * 72 * fator / 3600          # tempo normal: 72 s simulados por s; 20× → 1 dia em 60 s

    acion = [("Ventilador", "fanState", "fanCheck"), ("Bomba", "pumpState", "pumpCheck"),
             ("Lâmpadas", "lampState", "lampCheck"), ("Névoa", "mistState", "mistCheck")]
    guarda = resultado.get("guarda_s", 1.5)

    def fase_de(t):
        """A fase da medida; o 1,5 s depois de cada troca fica fora da conta do falhas.py ("transição")."""
        for f, letra in zip(ordem, "ABC"):
            if instante(fases[f]["inicio_utc"]) + guarda <= t <= instante(fases[f]["fim_utc"]):
                return letra
        return "transição"

    linhas = []
    with plt.rc_context(ORIGIN):
        fig, ax = plt.subplots(figsize=(8.0 * CM, 6.0 * CM))
        for i, (nome, rele, check) in enumerate(acion):
            y = len(acion) - 1 - i
            estado = serie(TAB_ESP, rele, inicio, fim)
            conf = serie(TAB_ESP, check, inicio, fim)
            confere = dict(conf)
            for t, v in estado:
                linhas.append([datetime.fromtimestamp(t, timezone.utc).strftime("%Y-%m-%d %H:%M:%S.%f")[:-3],
                               f"{h(t):.2f}", fase_de(t), nome, v.strip('"'), confere.get(t, "").strip('"')])
            ligado = [h(t) for t, v in estado if v.strip('"').upper() in ("ON", "TRUE", "1")]
            falha = [h(t) for t, v in conf if "FALHA" in v.upper()]
            ax.scatter(ligado, [y + 0.14] * len(ligado), s=9, marker="|", color=PRETO, lw=0.6,
                       label="Relé ligado" if i == 0 else None)
            ax.scatter(falha, [y - 0.14] * len(falha), s=9, marker="|", color=VERM, lw=0.6,
                       label="Colateral: FALHA" if i == 0 else None)
        for f in ordem[1:]:
            ax.axvline(h(instante(fases[f]["inicio_utc"])), color=CINZA, lw=0.8, ls=(0, (4, 2)))
        for f, letra in zip(ordem, "ABC"):
            meio = (h(instante(fases[f]["inicio_utc"])) + h(instante(fases[f]["fim_utc"]))) / 2
            ax.text(meio, len(acion) - 0.42, letra, ha="center", va="bottom", fontsize=8, weight="bold")
        ax.set_ylim(-0.6, len(acion) + 0.55)
        ax.set_yticks(range(len(acion)))
        ax.set_yticklabels([a[0] for a in reversed(acion)])
        ax.tick_params(axis="y", which="both", left=False, right=False)
        ax.set_xlim(0, 216)
        ax.set_xticks(range(0, 217, 72))
        ax.set_xlabel("Tempo simulado (h)")
        ax.legend(loc="upper center", bbox_to_anchor=(0.5, 1.0), ncol=2, fontsize=6.5, markerscale=1.6,
                  handletextpad=0.3, columnspacing=1.2)
        moldura(ax)
        fig.tight_layout(pad=0.3)
        gravar(fig, "falha-forcada")
    linhas.sort()
    gravar_csv("fig6-falha-forcada.csv",
               ["instante_utc", "tempo_simulado_h", "fase", "acionador", "rele", "colateral"], linhas)


if __name__ == "__main__":
    pedidas = sys.argv[1:] or ["arquitetura", "gemeo", "cdf", "falha"]
    if "arquitetura" in pedidas:
        arquitetura()
    if "gemeo" in pedidas:
        gemeo_previsao()
    if "cdf" in pedidas:
        cdf_latencia()
    if "falha" in pedidas:
        falha_forcada()
