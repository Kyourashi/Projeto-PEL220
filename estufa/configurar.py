"""
Configura o tenant da estufa no FIWARE da Base (pode rodar mais de uma vez).

  1. cria (ou atualiza) a AgriGreenhouse:001 no Orion;
  2. confere que o clima não tem registro no tenant (o gravador-clima o substitui);
  3. provisiona o grupo de serviço e a ESP32 da estufa no IoT Agent;
     se o provisionamento mudou (dispositivo.json), reprovisiona a ESP32;
  4. cria (ou atualiza) as duas subscrições do histórico, para o Cygnus gravar
     no MySQL (banco "estufa"):
       - "Historico da estufa para o Cygnus": as medidas da ESP32;
       - "Clima externo para o Cygnus": cada leitura do gravador-clima.

Rode DEPOIS de subir orion, iot-agent e cygnus, e ANTES de subir a ESP32
(senão a primeira medida chega sem provisionamento e vira Thing:estufa001):

    cd fiware
    docker compose up -d --wait orion
    docker compose up -d --wait iot-agent
    docker compose up -d --wait cygnus
    python3 ../estufa/configurar.py
    docker compose up -d --build esp32-estufa
    docker compose up -d --build gravador-clima

Numa pilha que já roda, pare a ESP32 antes (docker compose stop esp32-estufa):
o reprovisionamento apaga e recria a entidade do nó.
"""

import json
import os
import pathlib
import re
import sys
import time
import urllib.error
import urllib.request

# No Windows (Git Bash/PowerShell) a saida pode estar em cp1252, que nao tem os simbolos dos avisos: forca UTF-8.
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

# FIWARE_HOST: onde as portas da Base estão (padrão: este computador). ORION, IOTA e CYGNUS_API trocam cada endereço
HOST = os.environ.get("FIWARE_HOST", "localhost")
ORION = os.environ.get("ORION", f"http://{HOST}:1026")   # o subir.ps1 sem Python usa a rede do Docker: http://orion:1026
IOTA = os.environ.get("IOTA", f"http://{HOST}:4041")
TENANT = {"fiware-service": "estufa", "fiware-servicepath": "/"}
RAIZ = pathlib.Path(__file__).resolve().parent.parent
MODELO = RAIZ / "modelo-dados"
CLIMA = "urn:ngsi-ld:WeatherObserved:FEI"

ATRIBUTOS_NO = ["temperature", "relativeHumidity", "vaporPressureDeficit", "soilMoisture", "illuminance",
                "outdoorIlluminance", "tankWaterVolume", "waterFlow", "fanState", "pumpState", "lampState", "mistState",
                "fanSpeed", "lampCurrent", "mistPressure", "fanCheck", "pumpCheck", "lampCheck", "mistCheck"]
ATRIBUTOS_CLIMA = ["temperature", "relativeHumidity", "windSpeed", "dateObserved", "source"]
# o gêmeo digital (estufa/gemeo): estimado, previsto, validação, anomalia e decisão, para comparar com o medido
ATRIBUTOS_GEMEO = ["temperatureEstimated", "heatBias", "temperatureForecast1h", "forecastError1h", "forecastMae1h",
                   "soilMoistureEstimated", "soilMoistureForecast1h", "hoursToIrrigation", "nextIrrigationWater",
                   "tankAfterNextIrrigation", "vpdForecast1h", "evapotranspirationFactor", "anomaly", "lastDecision",
                   "decisionsCount", "twinMode", "temperatureMaxForecast24h",
                   # Aula 3: a incerteza do estimador vai junto do valor (1 desvio-padrão, em °C e %)
                   "temperatureUncertainty", "temperatureForecast1hUncertainty", "soilMoistureUncertainty",
                   # Aulas 5 e 6: notificações repetidas/perdidas e comandos confirmados pelo estado da ESP32
                   "commandsConfirmed", "commandsUnconfirmed", "droppedNotifications", "lostMeasurements",
                   # a previsão feita 1 h antes para o instante da medida (validação no painel)
                   "temperatureForecastedForNow", "soilMoistureForecastedForNow"]


def subscricao(descricao, entidades, atributos, condicao=None):
    return {
        "description": descricao,
        "subject": {"entities": entidades, "condition": {"attrs": condicao or atributos}},
        "notification": {
            "http": {"url": "http://cygnus:5050/notify"},   # nome do serviço: quem envia é o Orion, de dentro da rede
            "attrs": atributos,
            "attrsFormat": "normalized",                    # o Cygnus precisa de type e metadata
        },
        # sem throttling: no Orion ele vale para a subscrição inteira, não por entidade,
        # e descarta histórico quando a subscrição cobre mais de uma entidade (Aula 8)
    }


SUBSCRICOES = [
    subscricao("Historico da estufa para o Cygnus", [{"idPattern": ".*", "type": "Device"}], ATRIBUTOS_NO),
    subscricao("Clima externo para o Cygnus", [{"id": CLIMA, "type": "WeatherObserved"}], ATRIBUTOS_CLIMA),
    subscricao("Gemeo digital para o Cygnus", [{"idPattern": ".*", "type": "DigitalTwin"}], ATRIBUTOS_GEMEO,
               condicao=["temperatureEstimated"]),          # uma notificação por passo do gêmeo
]


def req(metodo, url, corpo=None, cabecalhos=True):
    dados = json.dumps(corpo).encode() if corpo is not None else None
    cab = dict(TENANT) if cabecalhos else {}
    if dados is not None:
        cab["Content-Type"] = "application/json"
    r = urllib.request.Request(url, data=dados, headers=cab, method=metodo)
    try:
        with urllib.request.urlopen(r, timeout=10) as resp:
            texto = resp.read().decode()
            return resp.status, (json.loads(texto) if texto else None), resp.headers
    except urllib.error.HTTPError as e:
        texto = e.read().decode()
        return e.code, (json.loads(texto) if texto else None), e.headers


def esperar(nome, url):
    for _ in range(30):
        try:
            s, _, _ = req("GET", url, cabecalhos=False)
            if s == 200:
                print(f"  ✓ {nome} no ar")
                return
        except OSError:
            pass
        time.sleep(2)
    sys.exit(f"  ✗ {nome} não respondeu em {url}: suba-o antes (docker compose up -d --wait …)")


def passo(nome, ok, detalhe=""):
    print(("  ✓ " if ok else "  ✗ ") + nome + ("" if ok else f" → {detalhe}"))
    if not ok:
        sys.exit(1)


def essencia(d):
    """O que importa comparar entre o dispositivo provisionado e o arquivo."""
    return {
        "entidade": (d.get("entity_name"), d.get("entity_type"), d.get("transport")),
        "medidas": sorted((a["object_id"], a["name"], a["type"], json.dumps(a.get("metadata"), sort_keys=True))
                          for a in d.get("attributes", [])),
        "comandos": sorted(c["name"] for c in d.get("commands", [])),
        "estaticos": sorted((a["name"], a["type"], json.dumps(a["value"]), json.dumps(a.get("metadata"), sort_keys=True))
                            for a in d.get("static_attributes", [])),
    }


def essencia_sub(s):
    n = s.get("notification", {})
    return (s["subject"]["entities"], s["subject"].get("condition", {}).get("attrs"), n.get("attrs"),
            n.get("http", {}).get("url"), n.get("attrsFormat"), s.get("throttling") or 0)


print("0. Serviços")
esperar("Orion", f"{ORION}/version")
esperar("IoT Agent", f"{IOTA}/iot/about")
esperar("Cygnus", os.environ.get("CYGNUS_API", f"http://{HOST}:5080") + "/v1/version")

print("1. A estufa no Orion (tenant estufa)")
estufa = json.loads((MODELO / "exemplos" / "AgriGreenhouse.json").read_text(encoding="utf-8"))
s, r, _ = req("POST", f"{ORION}/v2/op/update", {"actionType": "append", "entities": [estufa]})
passo("AgriGreenhouse:001 criada/atualizada (204)", s == 204, r)

print("1b. Os limites da regra da ESP32 batem com os da estufa no Orion?")
# A ESP32 decide os relés na borda com os limites do docker-compose.override.yml; as páginas e o painel
# usam os da AgriGreenhouse no Orion. Se divergirem, o controle e a tela contam histórias diferentes.
PARES = {"LIGA_VENT": "fanOnTemperature", "DESLIGA_VENT": "fanOffTemperature",
         "LIGA_BOMBA": "irrigationOnSoilMoisture", "DESLIGA_BOMBA": "irrigationOffSoilMoisture",
         "LIGA_LUZ": "lampOnOutdoorIlluminance", "DESLIGA_LUZ": "lampOffOutdoorIlluminance",
         "LIGA_NEBLINA": "mistOnVaporPressureDeficit", "DESLIGA_NEBLINA": "mistOffVaporPressureDeficit",
         "CAIXA_MINIMA": "irrigationMinTankVolume"}
compose = (RAIZ / "fiware" / "docker-compose.override.yml").read_text(encoding="utf-8")
esp32 = {k: float(v) for k, v in re.findall(r"^\s*-\s*([A-Z_]+)=([0-9.]+)", compose, re.M) if k in PARES}
s, no_orion, _ = req("GET", f"{ORION}/v2/entities/urn:ngsi-ld:AgriGreenhouse:001?type=AgriGreenhouse&options=keyValues")
no_orion = no_orion if s == 200 and isinstance(no_orion, dict) else {}
diferentes = [f"{k} = {esp32[k]:g} na ESP32, {a} = {no_orion.get(a)} no Orion" for k, a in PARES.items()
              if k in esp32 and no_orion.get(a) is not None and abs(esp32[k] - float(no_orion[a])) > 1e-9]
faltando = [f"{k} não encontrado no compose" for k in PARES if k not in esp32]
if diferentes or faltando:
    print("  ⚠ limites diferentes: a regra da ESP32 não segue o Orion (corrija o compose ou o AgriGreenhouse.json):")
    for d in diferentes + faltando:
        print("      " + d)
else:
    print(f"  ✓ os {len(PARES)} limites da ESP32 são iguais aos da AgriGreenhouse:001")

print("2. O clima vem do gravador-clima, não de registro")
s, registros, _ = req("GET", f"{ORION}/v2/registrations")
do_clima = [x["id"] for x in (registros or [])
            if any(e.get("id") == CLIMA or e.get("type") == "WeatherObserved"
                   for e in x.get("dataProvided", {}).get("entities", []))]
passo("nenhum registro do clima no tenant estufa", not do_clima,
      f"apague {do_clima} (DELETE /v2/registrations/<id>, fiware-service: estufa): com registro e "
      "gravação juntos, o Orion mistura as fontes (o gravado sai do Orion; o que falta, do provedor)")

print("3. A ESP32 da estufa no IoT Agent")
s, r, _ = req("POST", f"{IOTA}/iot/services", json.loads((MODELO / "provisionamento" / "grupo.json").read_text(encoding="utf-8")))
passo("grupo de serviço (201, ou 409 se já existe)", s in (201, 409), r)
provisionamento = json.loads((MODELO / "provisionamento" / "dispositivo.json").read_text(encoding="utf-8"))
arquivo = provisionamento["devices"][0]
s, atual, _ = req("GET", f"{IOTA}/iot/devices/{arquivo['device_id']}")
if s == 200 and essencia(atual) == essencia(arquivo):
    print(f"  ✓ dispositivo {arquivo['device_id']} já provisionado como em dispositivo.json")
else:
    if s == 200:
        print(f"  • dispositivo.json mudou: reprovisionando {arquivo['device_id']}")
        req("DELETE", f"{IOTA}/iot/devices/{arquivo['device_id']}")
        req("DELETE", f"{ORION}/v2/entities/{arquivo['entity_name']}?type={arquivo['entity_type']}")
    s, r, _ = req("POST", f"{IOTA}/iot/devices", provisionamento)
    passo(f"dispositivo {arquivo['device_id']} provisionado (201)", s == 201, r)

print("4. As subscrições do histórico (Orion → Cygnus → MySQL)")
s, lista, _ = req("GET", f"{ORION}/v2/subscriptions?limit=100")
ids = {}
for sub in SUBSCRICOES:
    existente = [x for x in (lista or []) if x.get("description") == sub["description"]]
    if existente and essencia_sub(existente[0]) == essencia_sub(sub):
        ids[sub["description"]] = existente[0]["id"]
        print(f"  ✓ \"{sub['description']}\" já existe: {existente[0]['id']}")
    elif existente:
        sid = existente[0]["id"]
        s, r, _ = req("PATCH", f"{ORION}/v2/subscriptions/{sid}",
                      {"subject": sub["subject"], "notification": sub["notification"],
                       "throttling": 0})                 # 0 tira o throttling de uma subscrição antiga
        passo(f"\"{sub['description']}\" atualizada (204): {sid}", s == 204, r)
        ids[sub["description"]] = sid
    else:
        s, r, cab = req("POST", f"{ORION}/v2/subscriptions", sub)
        passo(f"\"{sub['description']}\" criada (201)", s == 201, r)
        ids[sub["description"]] = cab["Location"].rsplit("/", 1)[-1]

print("\nPronto. Agora suba (ou reconstrua) a ESP32, o gravador do clima e o painel:")
print("    docker compose up -d --build esp32-estufa")
print("    docker compose up -d --build gravador-clima")
print("    docker compose up -d grafana-estufa      # http://localhost:3002")
print("Status das subscrições (fiware-service: estufa):")
for descricao, sid in ids.items():
    print(f"    GET {ORION}/v2/subscriptions/{sid}   ({descricao})")
