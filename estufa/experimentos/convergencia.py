"""
Convergência do gêmeo (ISO/IEC 30173, Aula 10): o estado digital acompanha o físico?

  py estufa/experimentos/convergencia.py

Lê o histórico do Cygnus no MySQL (contêiner db-mysql) e compara, só nos trechos em
tempo normal (uma medida a cada ~5 s), cada estimativa que o gêmeo publicou com a medida
que ele tinha acabado de receber:
  temperatura         temperatureEstimated  × temperature   (°C)
  umidade do solo     soilMoistureEstimated × soilMoisture  (%)

Mede a convergência como a Aula 10 mede: raiz do erro quadrático médio (REQM), com a
mediana e o p95 do erro absoluto. A estimativa já incorporou a medida (é a do filtro
depois da correção): a REQM diz o quanto o digital fica perto do físico. O quanto ele
ACERTA antes de ver a medida é a previsão, medida pelo persistencia.py.
"""
import math
import os
import statistics as st
import subprocess
from bisect import bisect_right
from datetime import datetime

TAB_ESP = "urn_ngsi-ld_Device_ESP32-001_Device"
TAB_GEMEO = "urn_ngsi-ld_DigitalTwin_Estufa-001_DigitalTwin"
NORMAL = (4.0, 6.5)                 # intervalo entre medidas no tempo normal, s
PARES = (("temperatura", "temperature", "temperatureEstimated", "°C"),
         ("umidade do solo", "soilMoisture", "soilMoistureEstimated", "%"))


def consulta(sql):
    saida = subprocess.run(
        ["docker", "exec", "-e", "MYSQL_PWD=123", "db-mysql", "mysql", "-uroot", "-N", "-B", "-e",
         "USE estufa; " + sql],
        capture_output=True, text=True, encoding="utf-8", check=True).stdout
    return [linha.split("\t") for linha in saida.splitlines() if linha]


def instante(texto):
    formato = "%Y-%m-%d %H:%M:%S.%f" if "." in texto else "%Y-%m-%d %H:%M:%S"
    return datetime.strptime(texto.strip(), formato).timestamp()


def serie(tabela, atributo):
    return [(instante(a), float(v)) for a, v in consulta(
        f"SELECT recvTime, attrValue FROM `{tabela}` WHERE attrName='{atributo}' ORDER BY recvTime")
        if v not in ("null", "")]


def main():
    print(f"Convergência do gêmeo: estimativa publicada × medida recebida (tempo normal, {datetime.now():%d/%m/%Y})")
    for nome, medido, estimado, unidade in PARES:
        med, est = serie(TAB_ESP, medido), serie(TAB_GEMEO, estimado)
        tempos = [m[0] for m in med]
        erros = []
        for te, e in est:
            k = bisect_right(tempos, te + 0.5) - 1      # a medida que o gêmeo acabou de receber
            if k >= 1 and NORMAL[0] <= tempos[k] - tempos[k - 1] <= NORMAL[1] and te - tempos[k] <= 5:
                erros.append(e - med[k][1])
        if not erros:
            print(f"  {nome:16s} sem pares em tempo normal")
            continue
        absolutos = sorted(abs(x) for x in erros)
        reqm = math.sqrt(st.mean(x * x for x in erros))
        p95 = absolutos[int(0.95 * (len(absolutos) - 1))]
        print(f"  {nome:16s} n = {len(erros):5d}   REQM = {reqm:.3f} {unidade}   viés = {st.mean(erros):+.3f}   "
              f"mediana = {st.median(absolutos):.3f}   p95 = {p95:.3f}   máx = {absolutos[-1]:.3f}")


if __name__ == "__main__":
    os.environ.setdefault("PYTHONUTF8", "1")
    main()
