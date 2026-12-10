"""
E5 · Os sensores colaterais percebem um acionador que não obedece?

  py estufa/experimentos/falhas.py [segundos_por_fase] [fator]
  py estufa/experimentos/falhas.py --recontar      (refaz a conta sobre as janelas da última rodada, ou do artigo)

Com o tempo acelerado (padrão 20x: um dia simulado em 60 s), roda três fases:
  A  sem falha               (deve dar 0 FALHA: nenhum alarme falso)
  B  as 4 cargas travadas    (o relé liga, mas a carga não responde: deve dar FALHA
                              em toda medida com o relé ligado, já na primeira)
  C  consertadas de novo     (deve voltar a OK)
Depois lê o histórico do Cygnus (MySQL) e conta, por acionador e fase, as medidas com o
relé ligado e quantas delas vieram com FALHA. Grava resultados/novas/falhas.json (fora do git): o
resultado do artigo, em resultados/falhas.json, nunca é regravado.
Volta a simulação ao modo normal no fim.
"""
import json
import pathlib
import subprocess
import sys
import time
import urllib.request
from datetime import datetime, timedelta, timezone

ESTUFA_3D = "http://localhost:3003"
TABELA = "urn_ngsi-ld_Device_ESP32-001_Device"
ACIONADORES = {"fan": ("fanState", "fanCheck"), "pump": ("pumpState", "pumpCheck"),
               "lamp": ("lampState", "lampCheck"), "mist": ("mistState", "mistCheck")}
SAIDA = pathlib.Path(__file__).resolve().parent / "resultados" / "novas" / "falhas.json"
DO_ARTIGO = SAIDA.parents[1] / "falhas.json"
# O recvTime do Cygnus chega centenas de ms depois da publicação: a 20x, as 2 ou 3 medidas publicadas logo antes
# da troca de fase caem na fase seguinte. Elas ficam fora da conta (o log da ESP32 mostra o FALHA na 1ª medida).
GUARDA_S = 1.5


def senha_controle():
    """A senha de controle da estufa 3D (só exigida com PUBLICAR_EM), do fiware/.env."""
    env = pathlib.Path(__file__).resolve().parents[2] / "fiware" / ".env"
    for linha in (env.read_text(encoding="utf-8").splitlines() if env.exists() else []):
        if linha.startswith("ESTUFA_SENHA_CONTROLE="):
            return linha.split("=", 1)[1].strip()
    return ""


def post(caminho, corpo):
    pedido = urllib.request.Request(ESTUFA_3D + caminho, data=json.dumps(corpo).encode(), method="POST",
                                    headers={"Content-Type": "application/json", "X-Controle-Senha": senha_controle()})
    with urllib.request.urlopen(pedido, timeout=10) as resposta:
        return json.loads(resposta.read())


def agora():
    """UTC, no mesmo formato do recvTime do Cygnus."""
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S.%f")[:23]


def falhar(ativa):
    for nome in ACIONADORES:
        post("/api/falha", {"acionador": nome, "ativa": ativa})


def historico(inicio, fim):
    """{recvTime: {atributo: valor}} das medidas entre inicio (+ a guarda) e fim."""
    inicio = (datetime.strptime(inicio, "%Y-%m-%d %H:%M:%S.%f") + timedelta(seconds=GUARDA_S)).strftime("%Y-%m-%d %H:%M:%S.%f")[:23]
    nomes = ",".join(f"'{a}'" for par in ACIONADORES.values() for a in par)
    sql = (f"USE estufa; SELECT recvTime, attrName, attrValue FROM `{TABELA}` "
           f"WHERE recvTime >= '{inicio}' AND recvTime < '{fim}' AND attrName IN ({nomes})")
    saida = subprocess.run(["docker", "exec", "db-mysql", "mysql", "-uroot", "-p123", "-N", "-B", "-e", sql],
                           capture_output=True, text=True, encoding="utf-8", check=True).stdout
    medidas = {}
    for linha in saida.splitlines():
        quando, nome, valor = linha.split("\t")
        medidas.setdefault(quando, {})[nome] = valor
    return [medidas[q] for q in sorted(medidas)]


def contar(medidas):
    resultado = {}
    for nome, (estado, conf) in ACIONADORES.items():
        ligadas = [m for m in medidas if m.get(estado) == "ON"]
        desligadas = [m for m in medidas if m.get(estado) == "OFF"]
        primeira = next((i for i, m in enumerate(medidas) if m.get(estado) == "ON"), None)
        resultado[nome] = {
            "medidas": len(medidas),
            "rele_ligado": len(ligadas),
            "rele_ligado_com_FALHA": sum(m.get(conf) == "FALHA" for m in ligadas),
            "rele_desligado_com_FALHA": sum(m.get(conf) == "FALHA" for m in desligadas),
            "primeira_medida_ligada": None if primeira is None else medidas[primeira].get(conf),
        }
    return resultado


def relatorio(resultado):
    resultado["guarda_s"] = GUARDA_S
    for dados in resultado["fases"].values():
        dados["acionadores"] = contar(historico(dados["inicio_utc"], dados["fim_utc"]))
    SAIDA.parent.mkdir(parents=True, exist_ok=True)
    SAIDA.write_text(json.dumps(resultado, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\n{'fase':20s} {'acionador':6s} {'relé ON':>8s} {'ON+FALHA':>9s} {'OFF+FALHA':>10s}  1ª ligada")
    for fase, dados in resultado["fases"].items():
        for nome, c in dados["acionadores"].items():
            print(f"{fase:20s} {nome:6s} {c['rele_ligado']:8d} {c['rele_ligado_com_FALHA']:9d} "
                  f"{c['rele_desligado_com_FALHA']:10d}  {c['primeira_medida_ligada']}")
    print(f"\ngravado em {SAIDA}")


def main():
    if sys.argv[1:2] == ["--recontar"]:              # refaz a conta sobre as janelas já gravadas
        origem = SAIDA if SAIDA.exists() else DO_ARTIGO
        return relatorio(json.loads(origem.read_text(encoding="utf-8")))
    duracao = float(sys.argv[1]) if len(sys.argv) > 1 else 180
    fator = float(sys.argv[2]) if len(sys.argv) > 2 else 20
    falhar(False)
    post("/api/modo", {"modo": "demo", "fator": fator})
    time.sleep(10)                                       # deixa a simulação e o gêmeo recomeçarem

    marcas = {}
    for fase, ativa in (("A_sem_falha", False), ("B_cargas_travadas", True), ("C_consertadas", False)):
        falhar(ativa)
        inicio = agora()
        print(f"fase {fase}: {duracao:.0f} s", flush=True)
        time.sleep(duracao)
        marcas[fase] = (inicio, agora())
    falhar(False)
    post("/api/modo", {"modo": "normal"})
    time.sleep(5)                                        # o Cygnus termina de gravar

    resultado = {"fator": fator, "segundos_por_fase": duracao,
                 "fases": {f: {"inicio_utc": i, "fim_utc": t} for f, (i, t) in marcas.items()}}
    relatorio(resultado)

if __name__ == "__main__":
    main()
