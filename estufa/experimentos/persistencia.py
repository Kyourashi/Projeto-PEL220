"""
Erro da previsão de 1 h da temperatura: gêmeo × persistência (linha de base).

  py estufa/experimentos/persistencia.py

Lê o histórico do Cygnus no MySQL (contêiner db-mysql) e compara, só nos
trechos em tempo normal (uma medida a cada ~5 s, 10 medidas = 1 h simulada):
  gêmeo        |forecastError1h|: a previsão feita há 1 h contra a medida de agora
  persistência |T(agora) − T(10 medidas antes)|: "daqui a 1 h está igual"
"""
import statistics as st
import subprocess
from bisect import bisect_right
from datetime import datetime

TAB_ESP = "urn_ngsi-ld_Device_ESP32-001_Device"
TAB_GEMEO = "urn_ngsi-ld_DigitalTwin_Estufa-001_DigitalTwin"
PASSOS_1H = 10                      # 6 min simulados por medida
NORMAL = (4.0, 6.5)                 # intervalo entre medidas no tempo normal, s


def consulta(sql):
    saida = subprocess.run(
        ["docker", "exec", "db-mysql", "mysql", "-uroot", "-p123", "-N", "-B", "-e", "USE estufa; " + sql],
        capture_output=True, text=True, encoding="utf-8", check=True).stdout
    return [linha.split("\t") for linha in saida.splitlines() if linha]


def instante(texto):
    formato = "%Y-%m-%d %H:%M:%S.%f" if "." in texto else "%Y-%m-%d %H:%M:%S"
    return datetime.strptime(texto.strip(), formato).timestamp()


def normal(tempos, k):
    """As PASSOS_1H medidas antes de k vieram em tempo normal, sem buraco."""
    if k < PASSOS_1H:
        return False
    return all(NORMAL[0] <= tempos[i] - tempos[i - 1] <= NORMAL[1] for i in range(k - PASSOS_1H + 1, k + 1))


def resumo(nome, xs):
    xs = sorted(xs)
    p95 = xs[int(0.95 * (len(xs) - 1))]
    print(f"{nome:13s} n = {len(xs):5d}   erro médio = {st.mean(xs):.2f} °C   "
          f"mediana = {st.median(xs):.2f}   p95 = {p95:.2f}   máx = {xs[-1]:.2f}")


def main():
    med = [(instante(a), float(v)) for a, v in consulta(
        f"SELECT recvTime, attrValue FROM `{TAB_ESP}` WHERE attrName='temperature' ORDER BY recvTime")
        if v not in ("null", "")]
    erros = [(instante(a), abs(float(v))) for a, v in consulta(
        f"SELECT recvTime, attrValue FROM `{TAB_GEMEO}` WHERE attrName='forecastError1h' ORDER BY recvTime")
        if v not in ("null", "")]
    tempos = [m[0] for m in med]

    persistencia = [abs(med[k][1] - med[k - PASSOS_1H][1]) for k in range(len(med)) if normal(tempos, k)]
    gemeo = []
    for te, e in erros:
        k = bisect_right(tempos, te + 0.5) - 1      # a medida que o gêmeo acabou de receber
        if normal(tempos, k):
            gemeo.append(e)

    resumo("gêmeo", gemeo)
    resumo("persistência", persistencia)


if __name__ == "__main__":
    main()
