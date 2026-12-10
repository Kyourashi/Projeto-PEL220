"""
============================================================================
 PEL220 - Projeto do grupo: estufa agrícola inteligente
----------------------------------------------------------------------------
 ESTUFA EM 3D: serve a página (web/) e o estado ATUAL da estufa, lido do Orion.

   GET /             a cena 3D (web/index.html, Three.js)
   GET /svg          a versão leve, isométrica em SVG (web/svg.html), sem WebGL
   GET /diagrama     o diagrama ao vivo: a arquitetura com os dados reais passando (web/diagrama.html)
   GET /api/estado   o "agora" das entidades do tenant estufa, em keyValues:
                     {"no": Device, "estufa": AgriGreenhouse, "clima": WeatherObserved,
                      "gemeo": DigitalTwin, "agora": hora do servidor,
                      "simulacao": o modo da ESP32 simulada, "modo": o nome dele,
                      "inicio": desde quando vale (a narração do modo tudo recomeça se mudar)}
   POST /api/modo    o seletor de modo das páginas: {"modo": "normal" | "demo" | "caixa" | "tudo",
                     "fator": 1 a 20 (opcional)}. Pede o modo à ESP32 SIMULADA (porta de controle
                     interna, 8081) e recomeça o gêmeo do zero. A placa real não tem esse controle.
   GET  /api/saude   para o diagrama: cada serviço responde? (HTTP ou TCP, em ms) e as subscrições do
                     Orion (status, notificações enviadas, a última, falhas)
   GET  /api/falha   as cargas travadas de propósito na ESP32 simulada: {"falhas": [...]}
   POST /api/falha   {"acionador": "fan" | "pump" | "lamp" | "mist" | "todos", "ativa": true | false}:
                     trava a carga (o relé liga, o sensor colateral não confirma) ou conserta

 O navegador nunca fala com o Orion: este servidor faz a ponte, com os
 cabeçalhos do tenant. Assim não é preciso abrir CORS no Orion nem expor a
 porta 1026. O Grafana mostra o passado (MySQL); esta página mostra o
 presente (Orion) e o que o gêmeo digital (estufa/gemeo) prevê e decide.

 Variáveis de ambiente (padrão entre parênteses):
   ORION (http://orion:1026)  FIWARE_SERVICE (estufa)  FIWARE_SERVICEPATH (/)
   PORTA (3003)  ESP32_CONTROLE (http://esp32-estufa:8081)  GEMEO (http://gemeo:3004)
   GEMEO_TOKEN: o segredo que o gêmeo exige no POST /reiniciar (fiware/.env)
   CONTROLE_SENHA (ESTUFA_SENHA_CONTROLE do fiware/.env) e PUBLICAR_EM: ver abaixo

 Segurança (risco R9, docs/modelo-ameacas.md): o seletor de modo e as falhas mudam a simulação.
 Por padrão a 3003 só atende este computador (127.0.0.1) e os POST não pedem senha. Com PUBLICAR_EM
 (a página aberta para a rede, na demonstração), os POST /api/modo e /api/falha passam a exigir o
 cabeçalho X-Controle-Senha: a página pede a senha uma vez; os scripts a leem do fiware/.env.
============================================================================
"""

import hmac
import json
import os
import pathlib
import socket
import threading
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

ORION = os.getenv("ORION", "http://orion:1026")
TENANT = {"fiware-service": os.getenv("FIWARE_SERVICE", "estufa"),
          "fiware-servicepath": os.getenv("FIWARE_SERVICEPATH", "/")}
PORTA = int(os.getenv("PORTA", "3003"))
ESP32_CONTROLE = os.getenv("ESP32_CONTROLE", "http://esp32-estufa:8081")   # só a ESP32 simulada tem
GEMEO = os.getenv("GEMEO", "http://gemeo:3004")
GEMEO_TOKEN = os.getenv("GEMEO_TOKEN", "")
CONTROLE_SENHA = os.getenv("CONTROLE_SENHA", "")
# aberta para a rede (PUBLICAR_EM diferente de 127.0.0.1): o controle exige a senha
EXIGE_SENHA = os.getenv("PUBLICAR_EM", "").strip() not in ("", "127.0.0.1", "localhost")
# O seletor de modo: o que cada modo pede à ESP32 simulada (aceleração, estado de partida e atraso).
# Com 6 min por medida, a boia põe 18 L por passo: a caixa precisa começar em 40 L para a proteção
# (bomba bloqueada abaixo de 100 L) aparecer antes de a boia passar dos 100 L.
MODOS = {
    "normal": {"aceleracao": 1},
    "demo": {"aceleracao": 8, "solo": 31},                              # a aspersão liga logo
    "caixa": {"aceleracao": 8, "solo": 31, "caixa": 40},                # bomba bloqueada, a boia libera
    "tudo": {"aceleracao": 4, "solo": 31, "caixa": 40, "hora": 2, "atraso": 20},   # um dia narrado
}
_simulacao = {"valor": None, "quando": 0.0}
_trava = threading.Lock()
WEB = pathlib.Path(__file__).resolve().parent / "web"
ENTIDADES = {
    "no": "urn:ngsi-ld:Device:ESP32-001",
    "estufa": "urn:ngsi-ld:AgriGreenhouse:001",
    "clima": "urn:ngsi-ld:WeatherObserved:FEI",
    "gemeo": "urn:ngsi-ld:DigitalTwin:Estufa-001",          # o gêmeo digital (estufa/gemeo)
}


def ler(eid):
    """Uma entidade em keyValues; None se ela ainda não existe (404)."""
    pedido = urllib.request.Request(f"{ORION}/v2/entities/{eid}?options=keyValues", headers=TENANT)
    try:
        with urllib.request.urlopen(pedido, timeout=4) as resposta:
            return json.load(resposta)
    except urllib.error.HTTPError as erro:
        if erro.code == 404:
            return None
        raise


def chamar(url, corpo=None, tempo=3, cabecalhos=None):
    """GET (ou POST com JSON) a um serviço da rede interna; devolve o JSON ou levanta OSError."""
    dados = None if corpo is None else json.dumps(corpo).encode()
    pedido = urllib.request.Request(url, data=dados, headers={"Content-Type": "application/json", **(cabecalhos or {})})
    with urllib.request.urlopen(pedido, timeout=tempo) as resposta:
        return json.load(resposta)


# A saúde de cada serviço, para o diagrama ao vivo: HTTP onde há uma rota de saúde, TCP onde só há a porta
# (MQTT, MySQL, MongoDB), e as subscrições do Orion (quantas notificações, a última, as falhas).
SONDAS = {
    "orion": ("http", f"{ORION}/version"),
    "mongo": ("tcp", ("mongo-db", 27017)),
    "iota": ("http", os.getenv("IOTA", "http://iot-agent-json:4041") + "/iot/about"),
    "mqtt": ("tcp", ("mosquitto", 8883)),          # a porta da estufa (TLS); a 1883 é só da Base
    "cygnus": ("http", os.getenv("CYGNUS", "http://cygnus:5080") + "/v1/version"),
    "mysql": ("tcp", ("mysql-db", 3306)),
    "grafana": ("http", os.getenv("GRAFANA", "http://grafana-estufa:3000") + "/api/health"),
    "gemeo": ("http", f"{GEMEO}/saude"),
    "meteo": ("http", os.getenv("CLIMA", "http://clima-externo:3010") + "/health"),
    "esp32": ("http", f"{ESP32_CONTROLE}/simulacao"),
}
_saude = {"valor": None, "quando": 0.0}
_trava_saude = threading.Lock()


def sondar(tipo, alvo):
    inicio = time.monotonic()
    try:
        if tipo == "tcp":
            socket.create_connection(alvo, timeout=1.5).close()
        else:
            with urllib.request.urlopen(alvo, timeout=1.5) as resposta:
                resposta.read(2048)
        return {"ok": True, "ms": round((time.monotonic() - inicio) * 1000)}
    except (OSError, ValueError) as erro:
        return {"ok": False, "erro": str(erro)[:120]}


def saude():
    with _trava_saude:
        if _saude["valor"] is not None and time.monotonic() - _saude["quando"] < 3:
            return _saude["valor"]
        resultado = {}
        fios = [threading.Thread(target=lambda n=n, s=s: resultado.__setitem__(n, sondar(*s))) for n, s in SONDAS.items()]
        for f in fios:
            f.start()
        for f in fios:
            f.join()
        subs = []
        try:
            pedido = urllib.request.Request(f"{ORION}/v2/subscriptions?limit=100", headers=TENANT)
            with urllib.request.urlopen(pedido, timeout=2) as resposta:
                for s in json.load(resposta):
                    n = s.get("notification", {})
                    subs.append({"descricao": s.get("description"), "status": s.get("status"),
                                 "url": (n.get("http") or n.get("httpCustom") or {}).get("url"), "enviadas": n.get("timesSent", 0),
                                 "ultima": n.get("lastNotification"), "sucesso": n.get("lastSuccess"),
                                 "falha": n.get("lastFailure"), "falhas": n.get("failsCounter", 0)})
        except (OSError, ValueError):
            pass
        _saude["valor"] = {"servicos": resultado, "subscricoes": subs,
                           "agora": datetime.now(timezone.utc).isoformat(timespec="seconds")}
        _saude["quando"] = time.monotonic()
        return _saude["valor"]


def simulacao(fresca=False):
    """O modo atual da ESP32 simulada (no máximo 2 s de idade); None se ela não tem o controle."""
    with _trava:
        if fresca or time.monotonic() - _simulacao["quando"] > 2:
            try:
                _simulacao["valor"] = chamar(f"{ESP32_CONTROLE}/simulacao", tempo=1.5)
            except (OSError, ValueError):
                _simulacao["valor"] = None
            _simulacao["quando"] = time.monotonic()
        return _simulacao["valor"]


class Pagina(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(WEB), **kwargs)

    def do_GET(self):
        if self.path.split("?")[0] == "/api/estado":
            try:
                corpo = {nome: ler(eid) for nome, eid in ENTIDADES.items()}
                corpo["agora"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
                sim = simulacao()
                corpo["simulacao"] = sim
                corpo["modo"], corpo["inicio"] = (sim or {}).get("modo", "normal"), (sim or {}).get("desde")
                self._json(200, corpo)
            except (OSError, ValueError) as erro:             # Orion fora do ar ou resposta estranha
                self._json(502, {"erro": f"Orion indisponível: {erro}"})
            return
        if self.path.split("?")[0] == "/api/modo":
            return self._json(200, {"modos": MODOS, "simulacao": simulacao(fresca=True)})
        if self.path.split("?")[0] == "/api/saude":
            return self._json(200, saude())
        if self.path.split("?")[0] == "/api/falha":
            try:
                return self._json(200, chamar(f"{ESP32_CONTROLE}/falha", tempo=1.5))
            except (OSError, ValueError) as erro:
                return self._json(502, {"erro": f"a ESP32 simulada não respondeu ({erro})"})
        if self.path.split("?")[0] in ("/svg", "/svg/"):
            self.path = "/svg.html"
        if self.path.split("?")[0] in ("/diagrama", "/diagrama/"):
            self.path = "/diagrama.html"
        super().do_GET()

    def _autorizado(self):
        if not EXIGE_SENHA:
            return True
        dada = self.headers.get("X-Controle-Senha", "")
        return bool(CONTROLE_SENHA) and hmac.compare_digest(dada.encode(), CONTROLE_SENHA.encode())

    def do_POST(self):
        if not self._autorizado():          # "senha": a página entende que deve pedir a senha
            return self._json(401, {"erro": "a página está aberta para a rede: o controle pede a senha "
                                            "(ESTUFA_SENHA_CONTROLE do fiware/.env)", "senha": True})
        if self.path.split("?")[0] == "/api/falha":
            try:
                corpo = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
                pedido = {"acionador": str(corpo.get("acionador", "")), "ativa": bool(corpo.get("ativa", True))}
            except (ValueError, TypeError, AttributeError):
                return self._json(400, {"erro": "JSON inválido"})
            try:
                return self._json(200, chamar(f"{ESP32_CONTROLE}/falha", pedido))
            except urllib.error.HTTPError as erro:
                return self._json(erro.code, {"erro": erro.read().decode("utf-8", "replace")})
            except (OSError, ValueError) as erro:
                return self._json(502, {"erro": f"a ESP32 simulada não respondeu ({erro}); rode bash estufa/subir.sh"})
        if self.path.split("?")[0] != "/api/modo":
            return self._json(404, {"erro": "use /api/modo ou /api/falha"})
        try:
            corpo = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
            nome = str(corpo.get("modo", ""))
            pedido = dict(MODOS[nome])
            if corpo.get("fator") not in (None, "") and nome != "normal":
                pedido["aceleracao"] = min(max(float(corpo["fator"]), 1), 20)
        except (ValueError, TypeError, KeyError, AttributeError):
            return self._json(400, {"erro": f"modo desconhecido; use um de {list(MODOS)}"})
        try:
            esp32 = chamar(f"{ESP32_CONTROLE}/simulacao", {"modo": nome, **pedido})
        except (OSError, ValueError) as erro:
            return self._json(502, {"erro": f"a ESP32 simulada não respondeu ({erro}); rode bash estufa/subir.sh "
                                            "para atualizar a pilha"})
        try:                                              # o gêmeo recomeça junto: filtros, relógio e contadores
            gemeo = chamar(f"{GEMEO}/reiniciar", {"hora": pedido.get("hora", 6)},   # já sabendo a hora da partida
                           cabecalhos={"X-Gemeo-Token": GEMEO_TOKEN})
        except (OSError, ValueError) as erro:
            gemeo = {"ok": False, "erro": str(erro)}
        print(f"[estufa-3d] modo {nome}: {pedido} · gêmeo reiniciado: {gemeo.get('ok')}", flush=True)
        simulacao(fresca=True)
        self._json(200, {"modo": nome, "esp32": esp32, "gemeo": gemeo})

    def _json(self, status, corpo):
        bruto = json.dumps(corpo, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(bruto)))
        self.end_headers()
        self.wfile.write(bruto)

    def end_headers(self):
        self.send_header("Cache-Control", "no-cache")           # a página nova aparece sem limpar o cache
        super().end_headers()

    def log_message(self, formato, *args):
        pass


if __name__ == "__main__":
    print(f"[estufa-3d] página em :{PORTA} · Orion {ORION} (tenant {TENANT['fiware-service']}) · "
          f"controle da simulação em {ESP32_CONTROLE} · "
          f"{'controle COM senha (aberta para a rede)' if EXIGE_SENHA else 'controle sem senha (só este computador)'}",
          flush=True)
    ThreadingHTTPServer(("0.0.0.0", PORTA), Pagina).serve_forever()
