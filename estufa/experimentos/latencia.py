"""
============================================================================
 PEL220 - Estufa: experimento de latência (docs/experimentos.md, pergunta E1 e E2)
----------------------------------------------------------------------------
 E1 · medida: quanto tempo do envio na ESP32 até o consumidor (o gêmeo) receber?
      Para cada mensagem, quatro instantes no mesmo relógio (o do host, que todos
      os contêineres compartilham):
        z    a ESP32 publica (campo "z" da medida → publishedAt)
        t1   o broker entrega a um assinante MQTT (usuário monitor, só leitura)
        t2   o IoT Agent recebe e carimba (TimeInstant)
        t3   a notificação do Orion chega a este script (subscrição, como a do gêmeo)
      Linha de base: um consumidor que CONSULTA o Orion por HTTP a cada P s (a página
      3D faz isso com P = 2 s): a idade do dado que ele vê é t_consulta − z.
 E2 · comando: quanto tempo do PATCH no Orion até o estado "OK" voltar da ESP32?
      PATCH mistOff → IoT Agent → MQTT → ESP32 → cmdexe → IoT Agent → Orion → notificação.

 Uso (de dentro da rede do Docker): bash estufa/experimentos/latencia.sh [n_medidas] [n_comandos] [rotulo]
 Grava latencia-<rotulo>.csv (uma linha por medida), consulta-<rotulo>.csv, comandos-<rotulo>.csv e
 resumo-<rotulo>.json em /resultados, que o latencia.sh liga a estufa/experimentos/resultados/novas/.
 Se já existir um resumo com o mesmo rótulo, para antes de começar: nada é regravado.
============================================================================
"""

import csv
import json
import math
import os
import socket
import statistics
import sys
import threading
import time
import urllib.request
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import paho.mqtt.client as mqtt

N_MEDIDAS = int(sys.argv[1]) if len(sys.argv) > 1 else 200
N_COMANDOS = int(sys.argv[2]) if len(sys.argv) > 2 else 30
ROTULO = sys.argv[3] if len(sys.argv) > 3 else "normal"
P_CONSULTA = float(os.getenv("P_CONSULTA", "2"))
ORION = "http://orion:1026"
TENANT = {"fiware-service": "estufa", "fiware-servicepath": "/"}
DEVICE = "urn:ngsi-ld:Device:ESP32-001"
SAIDA = "/resultados"
if os.path.exists(f"{SAIDA}/resumo-{ROTULO}.json"):
    sys.exit(f"O rótulo {ROTULO!r} já tem resultados em resultados/novas/: use outro rótulo (o 3º argumento).")
EU = socket.gethostname()                              # o Orion notifica este contêiner pelo nome
PORTA = 3999
agora_ms = lambda: time.time() * 1000

medidas = {}                                           # z → {"t1", "t2", "t3"}
consultas = []                                         # (t_consulta, z visto)
comandos = []                                          # (t_patch, t_ok)
trava = threading.Lock()
esperando_ok = {"desde": None, "evento": threading.Event()}


def iso_ms(iso):
    return datetime.fromisoformat(iso.replace("Z", "+00:00")).timestamp() * 1000


def orion(metodo, caminho, corpo=None):
    dados = None if corpo is None else json.dumps(corpo).encode()
    cab = {**TENANT, **({"Content-Type": "application/json"} if dados else {})}
    pedido = urllib.request.Request(ORION + caminho, data=dados, method=metodo, headers=cab)
    with urllib.request.urlopen(pedido, timeout=5) as r:
        return r.status, r.headers, r.read()


# --- t3: as notificações do Orion -------------------------------------------------------
class Notificacao(BaseHTTPRequestHandler):
    def do_POST(self):
        t3 = agora_ms()
        corpo = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))))
        self.send_response(204); self.end_headers()
        for e in corpo.get("data", []):
            z = e.get("publishedAt")
            with trava:
                if z is not None:
                    m = medidas.setdefault(int(z), {})
                    m.setdefault("t3", t3)
                    if e.get("TimeInstant"):
                        m.setdefault("t2", iso_ms(e["TimeInstant"]))
            desde = esperando_ok["desde"]
            if desde and e.get("mistOff_status") == "OK" and e.get("TimeInstant") and iso_ms(e["TimeInstant"]) > desde:
                esperando_ok["evento"].set()

    def log_message(self, *a):
        pass


servidor = ThreadingHTTPServer(("0.0.0.0", PORTA), Notificacao)
threading.Thread(target=servidor.serve_forever, daemon=True).start()
_, cab, _ = orion("POST", "/v2/subscriptions", {
    "description": f"latencia - experimento {ROTULO} - apague se sobrar",   # o Orion recusa ( ) na descricao
    "subject": {"entities": [{"id": DEVICE, "type": "Device"}]},
    "notification": {"http": {"url": f"http://{EU}:{PORTA}/notify"}, "attrsFormat": "keyValues",
                     "attrs": ["publishedAt", "TimeInstant", "mistOff_status"]},
    "throttling": 0})
SUB = cab["Location"].rsplit("/", 1)[-1]
print(f"subscrição {SUB} → http://{EU}:{PORTA}/notify", flush=True)

# --- t1: o broker entregando a um assinante -------------------------------------------
mon = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=f"latencia-{time.time_ns()}")
mon.username_pw_set("monitor", os.environ["MQTT_SENHA_MONITOR"])
mon.tls_set(ca_certs=os.getenv("MQTT_CA", "/tls/ca.crt"))           # a estufa só fala com TLS (8883, risco R2)


def ao_receber(cl, ud, msg):
    t1 = agora_ms()
    try:
        z = json.loads(msg.payload).get("z")
    except ValueError:
        return
    if z is not None:
        with trava:
            medidas.setdefault(int(z), {}).setdefault("t1", t1)


mon.on_message = ao_receber
mon.on_connect = lambda cl, ud, fl, rc, pr: cl.subscribe("/json/estufa/estufa001/attrs")
mon.connect("mosquitto", 8883, 30)
mon.loop_start()


# --- linha de base: consulta periódica por HTTP -------------------------------------------
def consultar():
    while not parar.is_set():
        try:
            _, _, corpo = orion("GET", f"/v2/entities/{DEVICE}/attrs/publishedAt/value")
            t = agora_ms()
            consultas.append((t, int(float(corpo))))
        except (OSError, ValueError):
            pass
        parar.wait(P_CONSULTA)


parar = threading.Event()
threading.Thread(target=consultar, daemon=True).start()

# --- E1: espera N medidas completas ---------------------------------------------------------
inicio = time.time()
completas = lambda: sum(1 for m in medidas.values() if {"t1", "t2", "t3"} <= m.keys())
while completas() < N_MEDIDAS and time.time() - inicio < 6 * 3600:
    time.sleep(1)
    if int(time.time() - inicio) % 30 == 0:
        print(f"  {completas()} de {N_MEDIDAS} medidas", flush=True)
parar.set()

# --- E2: comandos, um de cada vez ------------------------------------------------------------
for i in range(N_COMANDOS):
    esperando_ok["evento"].clear()
    t0 = agora_ms()
    esperando_ok["desde"] = t0
    orion("PATCH", f"/v2/entities/{DEVICE}/attrs?type=Device", {"mistOff": {"type": "command", "value": ""}})
    ok = esperando_ok["evento"].wait(10)
    comandos.append((t0, agora_ms() if ok else None))
    esperando_ok["desde"] = None
    time.sleep(1.5)

orion("DELETE", f"/v2/subscriptions/{SUB}")
mon.loop_stop()


# --- resultados --------------------------------------------------------------------------------
def resumo(valores):
    v = sorted(valores)
    if not v:
        return {"n": 0}
    p = lambda q: v[min(len(v) - 1, max(0, math.ceil(q * len(v)) - 1))]
    return {"n": len(v), "mediana": round(statistics.median(v), 1), "p95": round(p(0.95), 1), "p99": round(p(0.99), 1),
            "media": round(statistics.mean(v), 1), "desvio": round(statistics.pstdev(v), 1),
            "min": round(v[0], 1), "max": round(v[-1], 1)}


os.makedirs(SAIDA, exist_ok=True)
linhas = sorted((z, m) for z, m in medidas.items() if {"t1", "t2", "t3"} <= m.keys())[:N_MEDIDAS]
with open(f"{SAIDA}/latencia-{ROTULO}.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["z_ms", "broker_ms", "iot_agent_ms", "notificacao_ms"])
    for z, m in linhas:
        w.writerow([z, round(m["t1"] - z, 1), round(m["t2"] - z, 1), round(m["t3"] - z, 1)])
idades = [t - z for t, z in consultas if z >= (linhas[0][0] if linhas else 0)]
with open(f"{SAIDA}/consulta-{ROTULO}.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["t_consulta_ms", "z_visto_ms", "idade_ms"])
    for t, z in consultas:
        w.writerow([round(t), z, round(t - z, 1)])
with open(f"{SAIDA}/comandos-{ROTULO}.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["t_patch_ms", "ida_e_volta_ms"])
    for t0, t1 in comandos:
        w.writerow([round(t0), "" if t1 is None else round(t1 - t0, 1)])
z = [z for z, _ in linhas]
intervalo = statistics.median([b - a for a, b in zip(z, z[1:])]) if len(z) > 1 else None
# linha de base justa: para cada medida, quando a consulta periódica a PERCEBEU pela primeira vez
primeira = {}
for t, zv in consultas:
    primeira.setdefault(zv, t)
deteccao = [primeira[zz] - zz for zz in z if zz in primeira]
nao_vistas = sum(1 for zz in z if zz not in primeira)   # trocadas antes da consulta seguinte (P > intervalo)
res = {
    "rotulo": ROTULO, "inicio": datetime.fromtimestamp(inicio).isoformat(timespec="seconds"),
    "duracao_s": round(time.time() - inicio), "intervalo_mediano_entre_medidas_ms": intervalo,
    "esp32_ao_broker_entregar": resumo([m["t1"] - z for z, m in linhas]),
    "esp32_ao_iot_agent": resumo([m["t2"] - z for z, m in linhas]),
    "esp32_a_notificacao_do_orion": resumo([m["t3"] - z for z, m in linhas]),
    "iot_agent_a_notificacao": resumo([m["t3"] - m["t2"] for z, m in linhas]),
    f"linha_de_base_consulta_http_{P_CONSULTA:g}s_ate_perceber": resumo(deteccao),
    f"linha_de_base_consulta_http_{P_CONSULTA:g}s_medidas_nunca_vistas": nao_vistas,
    f"linha_de_base_consulta_http_{P_CONSULTA:g}s_idade_do_valor_lido": resumo(idades),
    "comando_ida_e_volta": resumo([t1 - t0 for t0, t1 in comandos if t1 is not None]),
    "comandos_sem_resposta_em_10s": sum(1 for _, t1 in comandos if t1 is None),
    "medidas_perdidas_no_orion": sum(1 for m in medidas.values() if "t1" in m and "t3" not in m),
}
with open(f"{SAIDA}/resumo-{ROTULO}.json", "w") as f:
    json.dump(res, f, indent=2, ensure_ascii=False)
print(json.dumps(res, indent=2, ensure_ascii=False), flush=True)
