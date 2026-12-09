"""
============================================================================
 PEL220 - Estufa: o teste das defesas do broker (docs/modelo-ameacas.md)
----------------------------------------------------------------------------
 Faz o papel do atacante na rede e confere, uma a uma, que o broker recusa
 (MQTT 5: o broker devolve o código do motivo em cada CONNACK, SUBACK e PUBACK).

   A1  medida falsa, anônima, no tópico da ESP32 → PUBACK 0x87 e o Orion não muda
   A2  comando falso, anônimo (pumpOn)           → PUBACK 0x87
   A3  espionar as medidas, anônimo              → nenhuma medida chega em 12 s
   A4  senha errada no usuário da ESP32          → CONNACK recusado (0x86 ou 0x87)
   A5  a ESP32 publicando como OUTRO nó          → PUBACK 0x87
   A6  a ESP32 mandando comando para si mesma    → PUBACK 0x87
   A7  medida falsa COM a senha da ESP32 (nó comprometido): o broker aceita, mas o
       gêmeo a rejeita e a estimativa dele não se mexe (defesa em profundidade)
   C1  controle: o fluxo legítimo continua (o monitor recebe a medida da ESP32)
   C2  controle: a Base do professor (tenant ccm130) segue anônima
   C3  controle: as subscrições MQTT da Aula 7 (pel220/#) seguem anônimas

 Roda dentro da rede do Docker, com a imagem da ESP32 (que já tem o paho-mqtt):
     bash estufa/seguranca/testar.sh
 Saída: uma linha por teste, e o código de saída 0 só se TODOS passarem.
 As senhas vêm do fiware/.env (o testar.sh o passa com --env-file). Os testes das
 portas (A8, C4) rodam no próprio testar.sh, fora da rede do Docker.
============================================================================
"""

import json
import os
import sys
import threading
import time
import urllib.request

import paho.mqtt.client as mqtt

BROKER = os.getenv("MQTT_HOST", "mosquitto")
ORION = os.getenv("ORION", "http://orion:1026")
GEMEO = os.getenv("GEMEO", "http://gemeo:3004")
TENANT = {"fiware-service": "estufa", "fiware-servicepath": "/"}
try:                                                   # do fiware/.env: no repositório não há senha
    SENHA_MONITOR = os.environ["MQTT_SENHA_MONITOR"]
    SENHA_ESP32 = os.environ["MQTT_SENHA_ESP32"]
except KeyError:
    sys.exit("Faltam as senhas do broker: rode pelo bash estufa/seguranca/testar.sh (lê o fiware/.env)")
FALSA = 99.9                                           # °C: a medida que o atacante tenta emplacar
resultados = []


def cliente(usuario=None, senha=None):
    """Conecta em MQTT 5 e devolve (cliente, código do CONNACK)."""
    c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=f"teste-{usuario or 'anonimo'}-{time.time_ns()}",
                    protocol=mqtt.MQTTv5)
    if usuario:
        c.username_pw_set(usuario, senha)
    pronto, codigo = threading.Event(), {}
    c.on_connect = lambda cl, ud, fl, rc, pr: (codigo.setdefault("rc", rc), pronto.set())
    c.connect(BROKER, 1883, keepalive=30)
    c.loop_start()
    pronto.wait(5)
    return c, codigo.get("rc")


def publicar(c, topico, corpo):
    """Publica com QoS 1 e devolve o código do PUBACK (0 = aceito; 0x87 = não autorizado)."""
    pronto, codigo = threading.Event(), {}
    c.on_publish = lambda cl, ud, mid, rc, pr: (codigo.setdefault("rc", rc), pronto.set())
    c.publish(topico, json.dumps(corpo), qos=1)
    pronto.wait(5)
    return codigo.get("rc")


def assinar(c, topico):
    pronto, codigo = threading.Event(), {}
    c.on_subscribe = lambda cl, ud, mid, rcs, pr: (codigo.setdefault("rc", rcs[0]), pronto.set())
    c.subscribe(topico, qos=0)
    pronto.wait(5)
    return codigo.get("rc")


def temperatura_no_orion():
    pedido = urllib.request.Request(f"{ORION}/v2/entities/urn:ngsi-ld:Device:ESP32-001/attrs/temperature/value",
                                    headers=TENANT)
    with urllib.request.urlopen(pedido, timeout=4) as r:
        return json.load(r)


def estado_do_gemeo():
    with urllib.request.urlopen(f"{GEMEO}/estado", timeout=4) as r:
        return json.load(r)


def registrar(codigo, ameaca, esperado, obtido, ok):
    resultados.append(ok)
    print(f"{'PASSOU' if ok else 'FALHOU'}  {codigo}  {ameaca}: esperado {esperado}, obtido {obtido}", flush=True)


def nome(rc):
    return "sem resposta" if rc is None else f"0x{rc.value:02X} ({rc})"


NEGADO = 0x87                                          # Not authorized
SENHA_ERRADA = 0x86                                    # Bad user name or password

# A1: medida falsa anônima
anon, rc = cliente()
rc = publicar(anon, "/json/estufa/estufa001/attrs", {"t": FALSA})
vistas = []                                            # a próxima medida real sobrescreve: olha o Orion a cada 0,1 s
for _ in range(30):
    vistas.append(temperatura_no_orion())
    time.sleep(0.1)
apareceu = FALSA in vistas
registrar("A1", "medida falsa anônima em /json/estufa/estufa001/attrs", f"PUBACK 0x87 e o Orion nunca com {FALSA} °C",
          f"PUBACK {nome(rc)}, Orion {'MOSTROU' if apareceu else 'nunca mostrou'} {FALSA} °C em 3 s",
          rc is not None and rc.value == NEGADO and not apareceu)

# A2: comando falso anônimo
rc = publicar(anon, "/estufa/estufa001/cmd", {"pumpOn": ""})
registrar("A2", "comando pumpOn anônimo em /estufa/estufa001/cmd", "PUBACK 0x87", f"PUBACK {nome(rc)}",
          rc is not None and rc.value == NEGADO)

# A3: espionar as medidas. O Mosquitto aceita a assinatura (SUBACK) e confere a ACL de leitura a cada
# mensagem: o teste é se alguma medida da estufa CHEGA ao espião em 12 s (a ESP32 publica a cada 5 s).
espiadas = []
anon.on_message = lambda cl, ud, msg: espiadas.append(msg.topic)
assinar(anon, "/json/estufa/#")
time.sleep(12)
registrar("A3", "espionar /json/estufa/# sem senha", "nenhuma medida em 12 s", f"{len(espiadas)} medidas", not espiadas)

# C2: a Base do professor segue anônima no tenant ccm130
rc = publicar(anon, "/json/ccm130/teste-seguranca/attrs", {"t": 20})
registrar("C2", "Base: publicar anônimo em /json/ccm130/…", "PUBACK 0x00", f"PUBACK {nome(rc)}", rc is not None and rc.value == 0)

# C3: as subscrições MQTT da Aula 7 (o Orion publica sem senha em pel220/…, o MQTTX assina pel220/#)
rc = publicar(anon, "pel220/teste-seguranca", {"aviso": "teste"})
registrar("C3", "Aula 7: publicar anônimo em pel220/…", "PUBACK aceito (< 0x80; 0x10 = ninguém assinando)",
          f"PUBACK {nome(rc)}", rc is not None and rc.value < 0x80)
anon.loop_stop(); anon.disconnect()

# A4: senha errada
c, rc = cliente("estufa001", "senha-errada")
registrar("A4", "conectar como estufa001 com senha errada", "CONNACK recusado (0x86 ou 0x87)", f"CONNACK {nome(rc)}",
          rc is not None and rc.value in (SENHA_ERRADA, NEGADO))   # o Mosquitto 2.0 responde 0x87
c.loop_stop()

# A5 e A6: a própria ESP32 fora dos seus tópicos (nó comprometido)
esp, rc = cliente("estufa001", SENHA_ESP32)
rc5 = publicar(esp, "/json/estufa/outro-no/attrs", {"t": FALSA})
registrar("A5", "estufa001 publicando como outro nó", "PUBACK 0x87", f"PUBACK {nome(rc5)}", rc5 is not None and rc5.value == NEGADO)
rc6 = publicar(esp, "/estufa/estufa001/cmd", {"pumpOn": ""})
registrar("A6", "estufa001 mandando comando a si mesma", "PUBACK 0x87", f"PUBACK {nome(rc6)}", rc6 is not None and rc6.value == NEGADO)

# A7: o nó comprometido (senha certa, tópico certo) publica um salto que a estufa não dá em 6 min.
# O broker não tem como saber: aceita. O gêmeo compara com o que o modelo esperava e rejeita.
antes = estado_do_gemeo()
t0, r0 = antes.get("temperatureEstimated"), antes.get("rejectedMeasurements") or 0
falsa = round(t0 + 8, 1)
rc7 = publicar(esp, "/json/estufa/estufa001/attrs", {"t": falsa})
depois = antes
for _ in range(40):                                    # até 4 s pela notificação Orion -> gêmeo
    time.sleep(0.1)
    depois = estado_do_gemeo()
    if (depois.get("rejectedMeasurements") or 0) > r0:
        break
r1, t1 = depois.get("rejectedMeasurements") or 0, depois.get("temperatureEstimated")
registrar("A7", f"estufa001 (senha certa) publicando {falsa} °C, com o gêmeo em {t0} °C",
          "o gêmeo rejeita e a estimativa fica (±1,5 °C)",
          f"PUBACK {nome(rc7)}, rejeitadas {r0} → {r1}, estimativa {t0} → {t1} °C",
          r1 == r0 + 1 and t1 is not None and abs(t1 - t0) < 1.5)
esp.loop_stop(); esp.disconnect()

# C1: o fluxo legítimo continua: o monitor (só leitura) recebe a próxima medida da ESP32 de verdade
mon, rc = cliente("monitor", SENHA_MONITOR)
chegou = threading.Event()
mon.on_message = lambda cl, ud, msg: chegou.set()
assinar(mon, "/json/estufa/estufa001/attrs")
ok = chegou.wait(20)
registrar("C1", "a ESP32 (com senha) continua publicando", "uma medida em até 20 s", "recebida" if ok else "nada", ok)
mon.loop_stop(); mon.disconnect()

if os.getenv("RESUMO", "1") == "1":                   # o testar.sh soma com os testes das portas
    print(f"\n{sum(resultados)} de {len(resultados)} testes passaram", flush=True)
sys.exit(0 if all(resultados) else 1)
