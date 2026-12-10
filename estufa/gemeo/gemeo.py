"""
============================================================================
 PEL220 - Projeto do grupo: estufa agrícola inteligente (cultura: alface)
----------------------------------------------------------------------------
 GÊMEO DIGITAL DA ESTUFA (entidade urn:ngsi-ld:DigitalTwin:Estufa-001).

 ISO/IEC 30173:2023: "representação digital de uma entidade-alvo com conexões
 de dados que permitem a convergência entre os estados físico e digital a uma
 taxa de sincronização apropriada". Aqui:

   entidade-alvo    a estufa (AgriGreenhouse:001), medida pela ESP32 (Device:ESP32-001)
   representação    um modelo térmico e hídrico PRÓPRIO do gêmeo (não é o código da ESP32)
   conexão físico   a subscrição "Gemeo digital: medidas da ESP32": o Orion avisa
   -> digital       POST /notify a cada medida (sem throttling)
   convergência     filtro de Kalman: o estado do modelo é corrigido por cada medida
   conexão digital  comandos pelo Orion (PATCH fanOn, pumpOn, mistOn): o IoT Agent os
   -> físico        leva por MQTT à ESP32, que responde em cmdexe
   taxa apropriada  uma medida a cada 6 min simulados; com o tau da estufa do curso (Aula 2:
                    15 min ventilada, 39 min fechada), o tempo de subida (2,2 tau) tem 5,5 e
                    14 amostras: a regra de controle digital pede de 4 a 10 por subida
                    (Åström; Wittenmark), e a dinâmica mais rápida (ventilada) fica dentro

 Pelo critério de Kritzinger et al. (2018), o fluxo é automático nos DOIS sentidos:
 o digital age sobre o físico. É o exemplo C da Aula 1: "modelo térmico sincronizado
 com sensores prevê a temperatura da próxima hora e liga o ventilador sozinho".

 Divisão de trabalho (Aula 2, onde processar):
   borda (ESP32)   a regra de histerese: proteção e autonomia; fora da faixa ela manda,
                   e continua mandando se a rede ou o gêmeo caírem
   névoa (gêmeo)   estimação, previsão e decisão ANTECIPADA dentro da faixa, onde a
                   borda não mexe: liga o ventilador antes do calor, a aspersão antes
                   do solo secar e a névoa antes do ar secar

 Serviços do gêmeo, a cada medida:
   1. sincroniza: dois filtros de Kalman de 2 estados
        calor  [temperatura, viés de calor]        (o viés absorve o que o modelo não vê)
        solo   [umidade do solo, fator de ET]      (o fator ajusta a evapotranspiração)
      o relógio do dia é estimado pela luz do teto (nascer e pôr do sol);
   2. prevê: roda o modelo 1 h e 24 h à frente, COM a regra da borda, e publica a
      previsão da próxima hora, as horas até a próxima irrigação e a água que ela leva;
   3. valida: compara a previsão feita há 1 h com a medida de agora (erro de 1 h);
   4. detecta anomalias: medida longe do modelo (inovação), vazão baixa com a bomba
      ligada, aspersão sem efeito no solo, caixa mudando sem explicação, ventilador sem efeito;
      e REJEITA a medida impossível (fora da física, ou um salto que o modelo não explica):
      ela não entra no filtro nem nas decisões (defesa em profundidade, docs/modelo-ameacas.md);
   5. decide e atua (GEMEO_COMANDA=1): ventilador, aspersão e névoa antecipados;
   6. publica tudo no Orion (DigitalTwin:Estufa-001) e responde cenários "e se":
        GET /e-se?fanOnTemperature=26&irrigationOnSoilMoisture=25&dias=2

 O que vem das outras aulas:
   Aula 2  o modelo é o balanço de energia C dT/dt = K (T_fora - T) + S(t), resolvido de forma
           exata a cada passo (S constante no passo); ventilada, o mesmo S sobre um K maior.
           Invariantes de segurança conferidos a cada medida (bomba com a caixa no mínimo; ar
           acima de INVARIANTE_TMAX). Medidas perdidas: o gêmeo só prediz, e segue
   Aula 3  o R do Kalman é a dispersão da medida (precisão), não a exatidão do DHT22 (±0,5 °C):
           filtrar melhora a precisão, não corrige a veracidade. A incerteza do estado (raiz de P)
           vai para o modelo de dados, no metadado "uncertainty" e em ...Uncertainty
   Aula 5  "pelo menos uma vez" exige receptor idempotente: a notificação repetida ou fora de
           ordem é descartada pelo instante (TimeInstant); os comandos são idempotentes
   Aula 6  o 204 do PATCH só diz que o Orion encaminhou; cmdexe diz que a ESP32 respondeu (com
           qualquer texto). O gêmeo confere a terceira confirmação, o ESTADO que a ESP32 informa
           (fanState, pumpState, mistState), e acusa o comando que não se confirmou

 HTTP (porta 3004): POST /notify (Orion) · POST /reiniciar · GET /estado · GET /e-se · GET /saude
   Os dois POST mudam o gêmeo (e, pelo /notify, comandam a estufa): exigem o cabeçalho
   X-Gemeo-Token com o GEMEO_TOKEN do fiware/.env. O Orion o manda pela subscrição (httpCustom);
   a estufa em 3D, ao trocar de modo. Sem ele: 401 (risco R8, docs/modelo-ameacas.md).

 Variáveis de ambiente (padrão entre parênteses):
   ORION (http://orion:1026) · FIWARE_SERVICE (estufa) · FIWARE_SERVICEPATH (/) · PORTA (3004)
   GEMEO_URL (http://gemeo:3004/notify): para onde o Orion manda as medidas
   GEMEO_TOKEN (obrigatório): o segredo dos POST; sem ele o gêmeo não sobe
   GEMEO_COMANDA (1): 0 = só observa e prevê (vira uma sombra digital, para comparar)
   INTERVALO (5) s · PERIODO_LUZ (1200) s: o relógio da ESP32 (cada medida = 6 min simulados)
   PICO_LUX (50000) · NOITE_LUX (500) · AMPLITUDE_FORA (6) °C · CAIXA_RETOMA (150) L
   INVARIANTE_TMAX (30) °C: acima disso a alface sofre calor (premissa da propriedade de segurança)
   PORTAO_SIGMA (6) · PORTAO_MIN (3) °C: a medida é rejeitada se a temperatura se afasta do que o
     modelo esperava mais que max(PORTAO_SIGMA desvios da inovação, PORTAO_MIN °C)
============================================================================
"""

import copy
import hmac
import json
import math
import os
import threading
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from statistics import median
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

# ---------------------------------------------------------------------------
# 1. Configuração
# ---------------------------------------------------------------------------
ORION = os.getenv("ORION", "http://orion:1026")
TENANT = {"fiware-service": os.getenv("FIWARE_SERVICE", "estufa"),
          "fiware-servicepath": os.getenv("FIWARE_SERVICEPATH", "/")}
PORTA = int(os.getenv("PORTA", "3004"))
GEMEO_URL = os.getenv("GEMEO_URL", "http://gemeo:3004/notify")
COMANDA = os.getenv("GEMEO_COMANDA", "1") == "1"
TOKEN = os.getenv("GEMEO_TOKEN", "")      # o .env o cria (criar_env.py); vazio = recusa todo POST

NO_ID, NO_TIPO = "urn:ngsi-ld:Device:ESP32-001", "Device"
ESTUFA_ID = "urn:ngsi-ld:AgriGreenhouse:001"
CLIMA_ID = "urn:ngsi-ld:WeatherObserved:FEI"
GEMEO_ID, GEMEO_TIPO = "urn:ngsi-ld:DigitalTwin:Estufa-001", "DigitalTwin"
DESCRICAO_SUB = "Gemeo digital: medidas da ESP32"

INTERVALO = float(os.getenv("INTERVALO", "5"))
PERIODO_LUZ = float(os.getenv("PERIODO_LUZ", "1200"))
DT = INTERVALO * 86400 / PERIODO_LUZ                    # s simulados por medida (360 s = 6 min)
MIN = DT / 60
PASSOS_DIA = round(86400 / DT)                          # medidas por dia simulado (240)
PASSOS_1H = max(1, round(3600 / DT))                    # 10
PICO_LUX = float(os.getenv("PICO_LUX", "50000"))
NOITE_LUX = float(os.getenv("NOITE_LUX", "500"))
NUVEM_MEDIA = 0.925                                     # o sol chega, em média, a 92,5 % do pico
AMPLITUDE_FORA = float(os.getenv("AMPLITUDE_FORA", "6"))
CAIXA_RETOMA = float(os.getenv("CAIXA_RETOMA", "150"))
VAZAO_BAIXA = 12.5                                      # L/min: o alerta de vazão baixa do projeto

# Modelo do gêmeo (premissas nominais; o Kalman corrige o que elas erram)
TAU_FECHADA, TAU_VENTILADA = 39 * 60, 15 * 60           # s: tau = C/K da estufa do curso (Aula 2)
RAZAO_K = TAU_VENTILADA / TAU_FECHADA                   # K_fechada / K_ventilada: o mesmo S esquenta menos
EXCESSO, GANHO_SOL = 1.5, 12.0                          # °C: S/K da estufa fechada (de noite e ao sol pleno)
INVARIANTE_TMAX = float(os.getenv("INVARIANTE_TMAX", "30"))   # °C: propriedade de segurança (premissa, alface)
NEVOA_C = 2.5
# Portão de plausibilidade (defesa em profundidade): mesmo com a senha certa no broker, uma medida
# falsa não engana o gêmeo. O salto de verdade (ex.: troca de modo) persiste e o gêmeo se ressincroniza.
PORTAO_SIGMA = float(os.getenv("PORTAO_SIGMA", "6"))    # desvios-padrão da inovação (NIS > 36)
PORTAO_MIN = float(os.getenv("PORTAO_MIN", "3"))        # °C: nunca rejeita abaixo disto num passo de 6 min
FAIXA_AR = (-10.0, 55.0)                                # °C: fora disto não é uma estufa de alface (física)
CONFIRMA_SALTO = 3                                      # medidas seguidas, coerentes, por >= 2 intervalos
AREA, PROF, EFICIENCIA, CAP_CAMPO = 25.2, 0.08, 0.85, 50.0
L_POR_PONTO = AREA * PROF * 10                          # 20,2 L por ponto de umidade do solo
VAZAO_LPM, BOIA_LPM, NEBLINA_LPM = 18.0, 3.0, 1.0

# Ruído do filtro (desvio-padrão): processo Q e medida R. R é a dispersão das leituras (precisão, Aula 3),
# não a exatidão de ±0,5 °C do DHT22: o erro sistemático não some filtrando; o viés de calor o absorve.
Q_T, Q_VIES, R_T = 0.15, 0.05, 0.15                     # °C
Q_SOLO, Q_FATOR, R_SOLO = 0.10, 0.01, 0.15              # pontos de umidade; fator de ET (adimensional)

# Limites: os da AgriGreenhouse no Orion (estes são só o padrão até a primeira leitura)
LIMITES = {"fanOnTemperature": 24, "fanOffTemperature": 22, "irrigationOnSoilMoisture": 30,
           "irrigationOffSoilMoisture": 45, "irrigationMinTankVolume": 100,
           "lampOnOutdoorIlluminance": 15000, "lampOffOutdoorIlluminance": 20000,
           "mistOnVaporPressureDeficit": 1.25, "mistOffVaporPressureDeficit": 0.95}


def log(*args):
    print("[gemeo]", *args, flush=True)


# ---------------------------------------------------------------------------
# 2. O modelo (a representação digital): funções puras, testáveis sem o Orion
# ---------------------------------------------------------------------------
def luz_prevista(fase):
    """Fração do pico de luz lá fora numa fase do dia (0 = nascer, pi = pôr do sol)."""
    return max(math.sin(fase), 0.0) * NUVEM_MEDIA


def temp_fora(media, fase):
    """Temperatura lá fora: a média do dia (a real, do clima) mais o ciclo diário."""
    return media + AMPLITUDE_FORA * math.sin(fase - math.pi / 3)


def coef_termico(ventilador):
    tau = TAU_VENTILADA if ventilador else TAU_FECHADA
    return 1 - math.exp(-DT / tau)


def equilibrio(t_fora, luz, ventilador, nevoa, vies):
    """T_fora + S/K (Aula 2): ventilada, o mesmo ganho S sobre um K maior."""
    s_k = (EXCESSO + GANHO_SOL * luz) * (RAZAO_K if ventilador else 1.0)
    return t_fora + s_k - (NEVOA_C if nevoa else 0.0) + vies


def umidade_alvo(t, solo, luz, ventilador, vazao, nevoa):
    return (74 - 1.8 * (t - 25) + 0.5 * (solo - 37.5) - 20 * luz - (8 if ventilador else 0)
            + 8 * vazao / VAZAO_LPM + (18 if nevoa else 0)) / 100


def calcular_vpd(t, ur):
    return 0.6108 * math.exp(17.27 * t / (t + 237.3)) * (1 - ur)


def et_mm_dia(luz, vpd):
    return 1.5 + 12.0 * luz + 3.0 * max(vpd - 0.8, 0.0)


def regra_borda(r, t, m, v, fora_lux, caixa, lim, bloqueada):
    """A histerese da ESP32 (o gêmeo a reproduz para prever o laço fechado). Devolve relés e bloqueio."""
    r = dict(r)
    if t >= lim["fanOnTemperature"]:
        r["fan"] = True
    elif t <= lim["fanOffTemperature"]:
        r["fan"] = False
    if caixa < lim["irrigationMinTankVolume"]:
        bloqueada = True
    elif caixa >= CAIXA_RETOMA:
        bloqueada = False
    if bloqueada:
        r["pump"] = False
    elif m <= lim["irrigationOnSoilMoisture"]:
        r["pump"] = True
    elif m >= lim["irrigationOffSoilMoisture"]:
        r["pump"] = False
    noite = fora_lux < NOITE_LUX
    if r["lamp"] and (noite or fora_lux >= lim["lampOffOutdoorIlluminance"]):
        r["lamp"] = False
    elif not r["lamp"] and not noite and fora_lux <= lim["lampOnOutdoorIlluminance"]:
        r["lamp"] = True
    if v >= lim["mistOnVaporPressureDeficit"]:
        r["mist"] = True
    elif v <= lim["mistOffVaporPressureDeficit"]:
        r["mist"] = False
    return r, bloqueada


def simular(x, passos, fase0, media_fora, lim, reles, bloqueada, capacidade=500.0, potencias=None):
    """Roda o modelo à frente, em laço fechado com a regra da borda. x = estado inicial (dict).
    Devolve a trajetória (lista de dicts) e totais de energia (Wh) e água (L)."""
    t, vies, m, fator, ur, caixa = x["t"], x["vies"], x["m"], x["fator"], x["ur"], x["caixa"]
    reles = dict(reles)
    traj, energia, agua = [], 0.0, 0.0
    for k in range(1, passos + 1):
        fase = fase0 + 2 * math.pi * k / PASSOS_DIA
        luz = luz_prevista(fase)
        tf = temp_fora(media_fora, fase)
        t += coef_termico(reles["fan"]) * (equilibrio(tf, luz, reles["fan"], reles["mist"], vies) - t)
        disponivel = caixa / MIN + BOIA_LPM
        vazao = min(VAZAO_LPM, disponivel) if reles["pump"] else 0.0
        nevoa = min(NEBLINA_LPM, disponivel - vazao) if reles["mist"] else 0.0
        caixa = min(max(caixa + (BOIA_LPM - vazao - nevoa) * MIN, 0.0), capacidade)
        ur += 0.15 * (umidade_alvo(t, m, luz, reles["fan"], vazao, reles["mist"]) - ur)
        ur = min(max(ur, 0.30), 0.95)
        vpd = calcular_vpd(t, ur)
        m += (vazao * MIN * EFICIENCIA - fator * et_mm_dia(luz, vpd) * AREA * DT / 86400) / L_POR_PONTO
        if m > CAP_CAMPO:
            m -= 0.5 * (m - CAP_CAMPO)
        agua += (vazao + nevoa) * MIN
        if potencias:
            energia += sum(potencias[a] for a in ("fan", "pump", "lamp", "mist") if reles[a]) * DT / 3600
        reles, bloqueada = regra_borda(reles, t, m, vpd, luz / NUVEM_MEDIA * PICO_LUX, caixa, lim, bloqueada)
        traj.append({"k": k, "t": t, "m": m, "ur": ur, "vpd": vpd, "caixa": caixa, "vazao": vazao,
                     "luz": luz, **{f"r_{a}": reles[a] for a in reles}})
    return traj, energia, agua


class Kalman2:
    """Filtro de Kalman de 2 estados: x = [grandeza medida, parâmetro lento]; mede-se só x[0]."""

    def __init__(self, x0, p0, q, r):
        self.x = list(x0)
        self.P = [[p0[0], 0.0], [0.0, p0[1]]]
        self.Q = [[q[0] ** 2, 0.0], [0.0, q[1] ** 2]]
        self.R = r ** 2
        self.inovacao, self.S = 0.0, 1.0

    def prever(self, x_previsto, F):
        """x_previsto = f(x); F = jacobiano 2x2 de f."""
        P = self.P
        FP = [[F[i][0] * P[0][j] + F[i][1] * P[1][j] for j in range(2)] for i in range(2)]
        self.P = [[FP[i][0] * F[j][0] + FP[i][1] * F[j][1] + self.Q[i][j] for j in range(2)] for i in range(2)]
        self.x = list(x_previsto)

    def corrigir(self, z):
        self.inovacao = z - self.x[0]
        self.S = self.P[0][0] + self.R
        K = [self.P[0][0] / self.S, self.P[1][0] / self.S]
        self.x = [self.x[0] + K[0] * self.inovacao, self.x[1] + K[1] * self.inovacao]
        p00, p01, p10, p11 = self.P[0][0], self.P[0][1], self.P[1][0], self.P[1][1]
        self.P = [[(1 - K[0]) * p00, (1 - K[0]) * p01], [p10 - K[1] * p00, p11 - K[1] * p01]]

    def incerteza_adiante(self, F, passos):
        """Desvio-padrão de x[0] depois de `passos` predições sem medida (a previsão fica mais incerta)."""
        P = [linha[:] for linha in self.P]
        for _ in range(passos):
            FP = [[F[i][0] * P[0][j] + F[i][1] * P[1][j] for j in range(2)] for i in range(2)]
            P = [[FP[i][0] * F[j][0] + FP[i][1] * F[j][1] + self.Q[i][j] for j in range(2)] for i in range(2)]
        return math.sqrt(max(P[0][0], 0.0))

    @property
    def nis(self):
        """Inovação normalizada ao quadrado: acima de 9 (3 sigma), a medida discorda do modelo."""
        return self.inovacao ** 2 / self.S


class RelogioDoDia:
    """Estima a fase do dia simulado pela luz do teto: zera no nascer do sol e acerta no pôr."""

    def __init__(self):
        self.k, self.k_nascer, self.anterior, self.subindo = 0, None, None, None

    def observar(self, lux):
        self.k += 1
        if self.anterior is not None:
            if self.anterior < NOITE_LUX <= lux:
                self.k_nascer = self.k                   # nasceu o sol
            elif self.anterior >= NOITE_LUX > lux:
                self.k_nascer = self.k - PASSOS_DIA / 2  # pôs o sol: meio dia depois do nascer
            elif self.k_nascer is None and lux >= NOITE_LUX:
                frac = min(lux / (PICO_LUX * NUVEM_MEDIA), 1.0)
                fase = math.asin(frac) if lux >= self.anterior else math.pi - math.asin(frac)
                self.k_nascer = self.k - fase / (2 * math.pi) * PASSOS_DIA
        self.anterior = lux

    @property
    def conhecido(self):
        return self.k_nascer is not None

    def fase(self, adiante=0):
        if self.k_nascer is None:
            return 1.5 * math.pi                          # sem pista: meia-noite (luz zero)
        return 2 * math.pi * ((self.k + adiante - self.k_nascer) % PASSOS_DIA) / PASSOS_DIA


def instante(texto):
    """TimeInstant (ISO 8601) em datetime; None se não houver ou não for uma data.
    Sem fuso ("2026-12-09T10:00:00") vale como UTC: misturar data com e sem fuso quebraria as contas."""
    if not isinstance(texto, str):
        return None
    try:
        quando = datetime.fromisoformat(texto.replace("Z", "+00:00"))
    except ValueError:
        return None
    return quando if quando.tzinfo else quando.replace(tzinfo=timezone.utc)


def numero(valor):
    """Valor numérico da notificação; None se faltar ou não for número (texto, NaN, infinito)."""
    if isinstance(valor, bool) or not isinstance(valor, (int, float)) or not math.isfinite(valor):
        return None
    return float(valor)


def seguro(texto):
    """O Orion recusa < > \" ' = ; ( ) nos valores de texto."""
    for c in '<>"\'=;()':
        texto = texto.replace(c, " ")
    return " ".join(texto.split())


# ---------------------------------------------------------------------------
# 3. O gêmeo: sincroniza, prevê, valida, detecta e decide a cada medida
# ---------------------------------------------------------------------------
class Gemeo:
    def __init__(self):
        self.lim = dict(LIMITES)
        self.media_fora = 20.0
        self.capacidade = 500.0
        self.potencias = {"fan": 541, "pump": 750, "lamp": 2000, "mist": 48}
        self.relogio = RelogioDoDia()
        self.calor = self.solo = None
        self.anterior = None                              # a medida anterior (relés que valeram no passo)
        self.bloqueada = False
        self.previsoes_1h = []                            # (k alvo, temperatura prevista, solo previsto)
        self.prevista_agora = None                        # a previsão feita há 1 h para esta medida
        self.erro_1h = None
        self.erros_1h = []
        self.contagem = {"nis_t": 0, "solo": 0, "caixa": 0, "vent": 0}
        self.anomalia = "nenhuma"
        self.decisao, self.n_decisoes, self.ultimo_comando = "nenhuma ainda", 0, {}
        self.saida = {}
        self.ultima_medida = None
        self.limites_invalidos = []              # limites do Orion que não são número (ler_contexto)
        self.amostras = 0
        self.ultimo_instante, self.intervalos = None, []
        self.descartadas = self.perdidas = self.ressincronizacoes = 0
        self.pendentes, self.confirmados, self.nao_confirmados = {}, 0, 0
        self.aviso_comando, self.aviso_ate = None, -1
        self.rejeitadas, self.ultima_rejeitada, self.suspeitas = 0, "nenhuma", []
        self.aviso_rejeicao, self.aviso_rej_ate = None, -1

    def passo(self, z):
        """Uma medida da ESP32 (keyValues). Devolve os comandos a mandar, [(comando, motivo)]."""
        t, m, v, h = (numero(z.get(a)) for a in ("temperature", "soilMoisture", "vaporPressureDeficit", "relativeHumidity"))
        fora, caixa, q = numero(z.get("outdoorIlluminance")) or 0.0, numero(z.get("tankWaterVolume")), numero(z.get("waterFlow")) or 0.0
        if None in (t, m, v, h, caixa):                    # faltou um valor, ou veio texto: a medida não entra
            return []
        # entrega (Aula 5): repetida ou fora de ordem é descartada pelo instante; perdas, só predição
        agora, extras = instante(z.get("TimeInstant")), 0
        # plausibilidade: a medida impossível não entra no filtro nem nas decisões (nem conta como passo)
        motivo = self._implausivel(z, t, m, v, fora, q, agora)
        if motivo:
            self.rejeitadas += 1
            self.ultima_rejeitada = seguro(motivo)
            self.aviso_rejeicao, self.aviso_rej_ate = f"medida rejeitada: {motivo}", self.relogio.k + 3
            self.anomalia = seguro(self.aviso_rejeicao)
            self.saida.update({"rejectedMeasurements": self.rejeitadas,
                               "lastRejectedMeasurement": self.ultima_rejeitada, "anomaly": self.anomalia})
            log("medida REJEITADA:", motivo)
            return []
        if agora is not None and self.ultimo_instante is not None:
            delta = (agora - self.ultimo_instante).total_seconds()
            if delta <= 0:
                self.descartadas += 1
                return []
            if delta > 60:                                # parada longa (ESP32 ou gêmeo reiniciados): recomeça
                self.calor = self.solo = None
                self.ressincronizacoes += 1
            else:
                nominal = median(self.intervalos) if len(self.intervalos) >= 5 else None
                if nominal and delta > 2.5 * nominal:
                    extras = min(round(delta / nominal) - 1, 10)
                    self.perdidas += extras
                self.intervalos = (self.intervalos + [delta])[-9:]
        if agora is not None:
            self.ultimo_instante = agora
        self.amostras += 1
        self.relogio.k += extras
        self.relogio.observar(fora)
        reles = {"fan": z.get("fanState") == "ON", "pump": z.get("pumpState") == "ON",
                 "lamp": z.get("lampState") == "ON", "mist": z.get("mistState") == "ON"}
        luz = fora / PICO_LUX
        fase = self.relogio.fase()

        # comando (Aula 6): confirmado só quando o ESTADO informado pela ESP32 muda
        for atuador, (k_env, cmd) in list(self.pendentes.items()):
            if reles[atuador]:
                self.confirmados += 1
                del self.pendentes[atuador]
            elif self.relogio.k - k_env >= 2:
                self.nao_confirmados += 1
                del self.pendentes[atuador]
                self.aviso_comando = (f"comando {cmd} sem confirmação: o 204 do Orion só diz que encaminhou, "
                                      f"e o estado informado pela ESP32 não mudou")
                self.aviso_ate = self.relogio.k + 3

        if self.calor is None:                            # primeira medida: o modelo nasce dela
            self.calor = Kalman2([t, 0.0], [R_T ** 2, 1.0], [Q_T, Q_VIES], R_T)
            self.solo = Kalman2([m, 1.0], [R_SOLO ** 2, 0.04], [Q_SOLO, Q_FATOR], R_SOLO)
        else:
            antes = self.anterior                         # os relés que valeram durante este passo
            for _ in range(extras):                       # medidas perdidas: só a predição
                self._predizer(antes, luz, fase, v, antes["q"])
            self._predizer(antes, luz, fase, v, q)
            self.calor.corrigir(t)
            self.solo.corrigir(m)
            self.solo.x[1] = min(max(self.solo.x[1], 0.3), 3.0)
            self._anomalias(z, antes, reles, q, caixa)

        # validação: a previsão feita há 1 h para agora
        alvo_k = self.relogio.k
        feitas = [p for p in self.previsoes_1h if p[0] == alvo_k]
        self.prevista_agora = feitas[0] if feitas else None
        if feitas:
            self.erro_1h = t - feitas[0][1]
            self.erros_1h = (self.erros_1h + [abs(self.erro_1h)])[-120:]
        self.previsoes_1h = [p for p in self.previsoes_1h if p[0] > alvo_k]

        # previsão: o modelo, em laço fechado com a borda, a partir do estado sincronizado
        _, self.bloqueada = regra_borda(reles, t, m, v, fora, caixa, self.lim, self.bloqueada)
        x = {"t": self.calor.x[0], "vies": self.calor.x[1], "m": self.solo.x[0], "fator": self.solo.x[1],
             "ur": h, "caixa": caixa}
        traj, _, _ = simular(x, PASSOS_DIA, fase, self.media_fora, self.lim, reles, self.bloqueada, self.capacidade)
        em_1h = traj[PASSOS_1H - 1]
        self.previsoes_1h.append((alvo_k + PASSOS_1H, em_1h["t"], em_1h["m"]))
        irrigar = next((p for p in traj if p["r_pump"]), None)
        horas_irrigar = 0.0 if reles["pump"] else (irrigar["k"] * DT / 3600 if irrigar else None)
        dose = None
        if irrigar:                                       # água da próxima irrigação e caixa no fim dela
            fim = next((p for p in traj[irrigar["k"] - 1:] if not p["r_pump"]), traj[-1])
            dose = sum(p["vazao"] for p in traj[irrigar["k"] - 1:fim["k"]]) * MIN
            caixa_depois = min(p["caixa"] for p in traj[irrigar["k"] - 1:fim["k"]])
        comandos = self._decidir(t, m, v, reles, caixa, traj) if COMANDA and self.relogio.conhecido else []

        c = coef_termico(reles["fan"])
        incerteza_1h = self.calor.incerteza_adiante([[1 - c, c], [0.0, 1.0]], PASSOS_1H)
        self.saida = {
            "temperatureEstimated": round(self.calor.x[0], 2), "heatBias": round(self.calor.x[1], 2),
            "temperatureUncertainty": round(math.sqrt(self.calor.P[0][0]), 3),
            "temperatureForecast1h": round(em_1h["t"], 2),
            "temperatureForecast1hUncertainty": round(incerteza_1h, 2),
            "temperatureMaxForecast24h": round(max(p["t"] for p in traj), 2),
            "forecastError1h": None if self.erro_1h is None else round(self.erro_1h, 2),
            # a previsão feita 1 h (simulada) antes PARA AGORA: o painel a desenha ao lado da medida,
            # sem deslocar o eixo, então vale em qualquer velocidade (tempo normal ou demonstração)
            "temperatureForecastedForNow": None if self.prevista_agora is None else round(self.prevista_agora[1], 2),
            "soilMoistureForecastedForNow": None if self.prevista_agora is None else round(self.prevista_agora[2], 2),
            "forecastMae1h": round(sum(self.erros_1h) / len(self.erros_1h), 2) if self.erros_1h else None,
            "soilMoistureEstimated": round(self.solo.x[0], 2), "evapotranspirationFactor": round(self.solo.x[1], 3),
            "soilMoistureUncertainty": round(math.sqrt(self.solo.P[0][0]), 3),
            "soilMoistureForecast1h": round(em_1h["m"], 2),
            "hoursToIrrigation": None if horas_irrigar is None else round(horas_irrigar, 1),
            "nextIrrigationWater": None if dose is None else round(dose),
            "tankAfterNextIrrigation": round(caixa_depois) if dose is not None else None,
            "vpdForecast1h": round(em_1h["vpd"], 2),
            "anomaly": self.anomalia, "lastDecision": self.decisao, "decisionsCount": self.n_decisoes,
            "commandsConfirmed": self.confirmados, "commandsUnconfirmed": self.nao_confirmados,
            "droppedNotifications": self.descartadas, "lostMeasurements": self.perdidas,
            "rejectedMeasurements": self.rejeitadas, "lastRejectedMeasurement": self.ultima_rejeitada,
            "twinMode": "gemeo digital: observa e comanda" if COMANDA else "sombra digital: so observa",
            "dayPhase": round(fase / (2 * math.pi) * 24, 1) if self.relogio.conhecido else None,
            "assimilatedSamples": self.amostras,
        }
        self.anterior = {**reles, "t": t, "m": m, "caixa": caixa, "q": q}
        self.ultima_medida = agora.isoformat(timespec="milliseconds").replace("+00:00", "Z") if agora else None
        return comandos

    def _implausivel(self, z, t, m, v, fora, q, agora):
        """Motivo para rejeitar a medida, ou None. Não mexe no filtro: prevê numa cópia."""
        if not FAIXA_AR[0] <= t <= FAIXA_AR[1] or not 0.0 <= m <= 100.0:
            self.suspeitas = []                           # fora da física: nunca vira ressincronização
            return f"fora da faixa física: ar a {t:.1f} °C, solo a {m:.1f} %"
        if self.calor is None or self.anterior is None:
            return None
        if agora is not None and self.ultimo_instante is not None:
            if (agora - self.ultimo_instante).total_seconds() > 60:
                return None                               # parada longa: o passo() ressincroniza do zero
        calor, solo = self.calor, self.solo
        self.calor, self.solo = copy.deepcopy(calor), copy.deepcopy(solo)
        try:
            self._predizer(self.anterior, fora / PICO_LUX, self.relogio.fase(1), v, q)
            esperado, desvio = self.calor.x[0], math.sqrt(self.calor.P[0][0] + self.calor.R)
        finally:
            self.calor, self.solo = calor, solo
        if abs(t - esperado) <= max(PORTAO_SIGMA * desvio, PORTAO_MIN):
            self.suspeitas = []
            return None
        # salto de verdade? várias medidas seguidas, coerentes entre si, por pelo menos dois intervalos
        if self.suspeitas and abs(t - self.suspeitas[-1][1]) > PORTAO_MIN:
            self.suspeitas = []
        self.suspeitas.append((agora, t))
        nominal = median(self.intervalos) if len(self.intervalos) >= 5 else INTERVALO
        inicio = self.suspeitas[0][0]
        duracao = (agora - inicio).total_seconds() if agora is not None and inicio is not None else 0.0
        if len(self.suspeitas) >= CONFIRMA_SALTO and duracao >= 1.8 * nominal:
            self.aviso_rejeicao = (f"salto confirmado por {len(self.suspeitas)} medidas em {duracao:.0f} s: "
                                   f"o gêmeo se ressincronizou em {t:.1f} °C")
            self.aviso_rej_ate = self.relogio.k + 3
            self.suspeitas = []
            self.calor = self.solo = None                 # o passo() recomeça o filtro desta medida
            self.ressincronizacoes += 1
            log(self.aviso_rejeicao)
            return None
        return f"ar a {t:.1f} °C, o modelo esperava {esperado:.1f} ± {desvio:.2f} °C"

    def _predizer(self, antes, luz, fase, v, q):
        """Predição do Kalman pelo modelo: calor (balanço de energia) e solo (balanço de água)."""
        c = coef_termico(antes["fan"])
        tf = temp_fora(self.media_fora, fase)
        t_prev = self.calor.x[0] + c * (equilibrio(tf, luz, antes["fan"], antes["mist"], self.calor.x[1]) - self.calor.x[0])
        self.calor.prever([t_prev, self.calor.x[1]], [[1 - c, c], [0.0, 1.0]])
        sai = et_mm_dia(luz, v) * AREA * DT / 86400 / L_POR_PONTO
        m_prev = self.solo.x[0] + q * MIN * EFICIENCIA / L_POR_PONTO - self.solo.x[1] * sai
        if m_prev > CAP_CAMPO:
            m_prev -= 0.5 * (m_prev - CAP_CAMPO)
        self.solo.prever([m_prev, self.solo.x[1]], [[1.0, -sai], [0.0, 1.0]])

    def _anomalias(self, z, antes, reles, q, caixa):
        """Discordâncias entre o físico e o digital que pedem atenção."""
        avisos = []
        self.contagem["nis_t"] = self.contagem["nis_t"] + 1 if self.calor.nis > 9 else 0
        if self.contagem["nis_t"] >= 3:
            avisos.append(f"temperatura fora do previsto pelo modelo por {self.contagem['nis_t']} medidas")
        if antes["pump"] and q < VAZAO_BAIXA and caixa >= self.lim["irrigationMinTankVolume"]:
            avisos.append(f"vazão baixa com a bomba ligada: {q:.1f} L/min, filtro ou cano entupido?")
        self.contagem["solo"] = self.contagem["solo"] + 1 if antes["pump"] and q >= VAZAO_BAIXA and self.solo.inovacao < -2.0 else 0
        if self.contagem["solo"] >= 2:
            avisos.append("aspersão sem efeito no solo: a água sai do cano mas o solo não sobe")
        esperado = (BOIA_LPM - q - (NEBLINA_LPM if antes["mist"] else 0.0)) * MIN
        esperado = min(esperado, self.capacidade - antes["caixa"])
        self.contagem["caixa"] = self.contagem["caixa"] + 1 if abs((caixa - antes["caixa"]) - esperado) > 25 else 0
        if self.contagem["caixa"] >= 2:
            avisos.append("a caixa muda diferente do previsto: vazamento ou boia com defeito?")
        self.contagem["vent"] = self.contagem["vent"] + 1 if antes["fan"] and self.calor.inovacao > 1.5 else 0
        if self.contagem["vent"] >= 2:
            avisos.append("ventilador ligado sem efeito: o ar esquenta mais que o previsto")
        # invariantes de segurança (Aula 2): o que nunca pode acontecer, conferido a cada medida
        if reles["pump"] and caixa < self.lim["irrigationMinTankVolume"] - 5:
            avisos.append("invariante violado: bomba ligada com a caixa abaixo do mínimo")
        if z["temperature"] > INVARIANTE_TMAX:
            avisos.append(f"invariante de projeto violado: ar a {z['temperature']:.1f} °C, acima de {INVARIANTE_TMAX:g} °C")
        if self.aviso_comando and self.relogio.k <= self.aviso_ate:
            avisos.append(self.aviso_comando)
        if self.aviso_rejeicao and self.relogio.k <= self.aviso_rej_ate:
            avisos.append(self.aviso_rejeicao)
        self.anomalia = seguro("; ".join(avisos).replace(";", " +")) if avisos else "nenhuma"

    def _decidir(self, t, m, v, reles, caixa, traj):
        """O digital age sobre o físico: antecipa, DENTRO da faixa, o que a borda faria tarde."""
        lim, comandos = self.lim, []
        prox = traj[:2]                                   # os próximos 24 min simulados
        k = self.relogio.k

        def pode(atuador):
            return k - self.ultimo_comando.get(atuador, -99) >= 3     # no máximo um comando a cada 3 medidas

        t_max = max(p["t"] for p in prox)
        if not reles["fan"] and t > lim["fanOffTemperature"] + 0.5 and t_max >= lim["fanOnTemperature"] and pode("fan"):
            comandos.append(("fanOn", f"prevê {t_max:.1f} °C em até {len(prox) * MIN:.0f} min: liga os ventiladores antes do calor"))
        m_min = min(p["m"] for p in traj[:PASSOS_1H])
        if (not reles["pump"] and not self.bloqueada and m <= lim["irrigationOnSoilMoisture"] + 3
                and m_min <= lim["irrigationOnSoilMoisture"] and caixa >= CAIXA_RETOMA and pode("pump")):
            comandos.append(("pumpOn", f"prevê o solo em {m_min:.1f} % em até 1 h: irriga antes de secar"))
        v_max = max(p["vpd"] for p in prox)
        if (not reles["mist"] and v > lim["mistOffVaporPressureDeficit"] + 0.1
                and v_max >= lim["mistOnVaporPressureDeficit"] and pode("mist")):
            comandos.append(("mistOn", f"prevê VPD {v_max:.2f} kPa em até {len(prox) * MIN:.0f} min: liga a névoa antes do ar secar"))
        for cmd, motivo in comandos:
            self.ultimo_comando[cmd.replace("On", "")] = k
            self.pendentes[cmd.replace("On", "")] = (k, cmd)   # espera o estado mudar (Aula 6)
            self.n_decisoes += 1
            self.decisao = seguro(f"{cmd}: {motivo}")
        return comandos

    def e_se(self, mudancas, dias=1.0):
        """Cenário: o modelo sincronizado roda à frente com outros limites (e só a regra da borda)."""
        if self.calor is None or self.anterior is None:
            return {"erro": "o gêmeo ainda não recebeu medidas"}
        lim = {**self.lim, **{k: float(v) for k, v in mudancas.items() if k in self.lim}}
        x = {"t": self.calor.x[0], "vies": self.calor.x[1], "m": self.solo.x[0], "fator": self.solo.x[1],
             "ur": 0.75, "caixa": self.anterior["caixa"]}
        reles = {a: self.anterior[a] for a in ("fan", "pump", "lamp", "mist")}
        passos = max(1, round(dias * PASSOS_DIA))
        resultado = {}
        for nome, limites in (("atual", self.lim), ("cenario", lim)):
            traj, energia, agua = simular(x, passos, self.relogio.fase(), self.media_fora, limites, reles,
                                          self.bloqueada, self.capacidade, self.potencias)
            ts = [p["t"] for p in traj]
            resultado[nome] = {
                "temperatura_min": round(min(ts), 1), "temperatura_max": round(max(ts), 1),
                "horas_acima_de_24C": round(sum(1 for x_ in ts if x_ > 24) * DT / 3600, 1),
                "solo_min": round(min(p["m"] for p in traj), 1), "caixa_min_L": round(min(p["caixa"] for p in traj)),
                "irrigacoes": sum(1 for a, b in zip(traj, traj[1:]) if b["r_pump"] and not a["r_pump"]),
                "agua_L": round(agua), "energia_kWh": round(energia / 1000, 2)}
        return {"dias": dias, "limites_mudados": {k: lim[k] for k in mudancas if k in lim}, **resultado}


# ---------------------------------------------------------------------------
# 4. Conexão com o Orion
# ---------------------------------------------------------------------------
def orion(metodo, caminho, corpo=None):
    cab = dict(TENANT)
    dados = None
    if corpo is not None:
        dados = json.dumps(corpo).encode()
        cab["Content-Type"] = "application/json"
    pedido = urllib.request.Request(ORION + caminho, data=dados, headers=cab, method=metodo)
    try:
        with urllib.request.urlopen(pedido, timeout=5) as r:
            texto = r.read().decode()
            return r.status, json.loads(texto) if texto else None
    except urllib.error.HTTPError as erro:
        return erro.code, erro.read().decode()


UNIDADES = {"temperatureEstimated": "CEL", "heatBias": "CEL", "temperatureForecast1h": "CEL",
            "temperatureMaxForecast24h": "CEL", "forecastError1h": "CEL", "forecastMae1h": "CEL",
            "soilMoistureEstimated": "P1", "soilMoistureForecast1h": "P1", "temperatureForecastedForNow": "CEL",
            "soilMoistureForecastedForNow": "P1", "hoursToIrrigation": "HUR",
            "nextIrrigationWater": "LTR", "tankAfterNextIrrigation": "LTR", "vpdForecast1h": "KPA",
            "dayPhase": "HUR", "temperatureUncertainty": "CEL", "temperatureForecast1hUncertainty": "CEL",
            "soilMoistureUncertainty": "P1"}
INCERTEZA_DE = {"temperatureEstimated": "temperatureUncertainty",          # o metadado "uncertainty" (Aula 3)
                "temperatureForecast1h": "temperatureForecast1hUncertainty",
                "soilMoistureEstimated": "soilMoistureUncertainty"}


def publicar(gemeo):
    """O estado do gêmeo vira uma entidade no Orion (e, pela subscrição do grupo, histórico no Cygnus)."""
    entidade = {"id": GEMEO_ID, "type": GEMEO_TIPO,
                "controlledAsset": {"type": "Relationship", "value": ESTUFA_ID},
                "refDevice": {"type": "Relationship", "value": NO_ID}}
    instante = gemeo.ultima_medida or datetime.now(timezone.utc).isoformat()
    for nome, valor in gemeo.saida.items():
        # sem previsão (ex.: nenhuma irrigação em 24 h): publica null, para o Orion não ficar com o valor antigo
        tipo = "Text" if isinstance(valor, str) else "Number"
        meta = {"TimeInstant": {"type": "DateTime", "value": instante}}
        if nome in UNIDADES:
            meta["unitCode"] = {"type": "Text", "value": UNIDADES[nome]}
        if nome in INCERTEZA_DE and gemeo.saida.get(INCERTEZA_DE[nome]) is not None:
            meta["uncertainty"] = {"type": "Number", "value": gemeo.saida[INCERTEZA_DE[nome]]}
        entidade[nome] = {"type": tipo, "value": valor, "metadata": meta}
    entidade["TimeInstant"] = {"type": "DateTime", "value": instante}
    status, resposta = orion("POST", "/v2/op/update", {"actionType": "append", "entities": [entidade]})
    if status != 204:
        log("publicar falhou:", status, resposta)


def comandar(comando, motivo):
    """Digital -> físico: o comando vai ao Orion, que o encaminha ao IoT Agent, que o publica por MQTT."""
    status, resposta = orion("PATCH", f"/v2/entities/{NO_ID}/attrs?type={NO_TIPO}",
                             {comando: {"type": "command", "value": ""}})
    log(f"comando {comando} -> HTTP {status} · {motivo}" + ("" if status == 204 else f" · {resposta}"))


def ler_contexto(gemeo):
    """Limites da estufa, temperatura real lá fora e valores nominais da ESP32, do próprio Orion."""
    # O Orion aceita qualquer valor num atributo (Aula 10, armadilha "regra sem validação"): um limite em
    # texto não pode parar o gêmeo. O que não é número fica de fora, o anterior continua valendo e o gêmeo acusa.
    invalidos = []
    status, estufa = orion("GET", f"/v2/entities/{ESTUFA_ID}?options=keyValues")
    if status == 200 and isinstance(estufa, dict):
        for chave in LIMITES:
            if chave in estufa:
                valor = numero(estufa[chave])
                if valor is None:
                    invalidos.append(chave)
                else:
                    gemeo.lim[chave] = valor
    status, clima = orion("GET", f"/v2/entities/{CLIMA_ID}?options=keyValues")
    if status == 200 and isinstance(clima, dict) and numero(clima.get("temperature")) is not None:
        gemeo.media_fora = numero(clima["temperature"])
    status, no = orion("GET", f"/v2/entities/{NO_ID}?options=keyValues")
    if status == 200 and isinstance(no, dict):
        gemeo.capacidade = numero(no.get("tankCapacity")) or gemeo.capacidade
        for a, atributo in (("fan", "fanRatedPower"), ("pump", "pumpRatedPower"),
                            ("lamp", "lampRatedPower"), ("mist", "mistRatedPower")):
            if numero(no.get(atributo)) is not None:
                gemeo.potencias[a] = numero(no[atributo])
    if invalidos != gemeo.limites_invalidos:
        log("limites que não são número (fica o anterior):", invalidos or "nenhum")
    gemeo.limites_invalidos = invalidos


def garantir_subscricao():
    """A conexão físico -> digital: o Orion avisa o gêmeo a cada medida completa (sem throttling)."""
    corpo = {"description": DESCRICAO_SUB,
             "subject": {"entities": [{"id": NO_ID, "type": NO_TIPO}], "condition": {"attrs": ["temperature"]}},
             # httpCustom: o Orion manda o token em cada notificação; quem não o tem leva 401
             "notification": {"httpCustom": {"url": GEMEO_URL, "headers": {"X-Gemeo-Token": TOKEN}},
                              "attrsFormat": "keyValues",
                              "attrs": ["temperature", "relativeHumidity", "vaporPressureDeficit", "soilMoisture",
                                        "illuminance", "outdoorIlluminance", "tankWaterVolume", "waterFlow",
                                        "fanState", "pumpState", "lampState", "mistState", "TimeInstant"]}}
    status, lista = orion("GET", "/v2/subscriptions?limit=100")
    existentes = [s for s in (lista or []) if isinstance(lista, list) and s.get("description") == DESCRICAO_SUB]
    if existentes:
        orion("PATCH", f"/v2/subscriptions/{existentes[0]['id']}",
              {"subject": corpo["subject"], "notification": corpo["notification"], "throttling": 0, "status": "active"})
        log("subscrição já existia: atualizada", existentes[0]["id"])
        return True
    status, _ = orion("POST", "/v2/subscriptions", corpo)
    log("subscrição criada" if status == 201 else f"subscrição falhou: {status}")
    return status == 201


# ---------------------------------------------------------------------------
# 5. Serviço HTTP: o Orion entrega as medidas em /notify
# ---------------------------------------------------------------------------
GEMEO = Gemeo()
TRAVA = threading.Lock()


class Servico(BaseHTTPRequestHandler):
    def _autorizado(self):
        """Os POST exigem o token (compare_digest: o tempo da comparação não entrega o segredo)."""
        dado = self.headers.get("X-Gemeo-Token", "")
        return bool(TOKEN) and hmac.compare_digest(dado.encode(), TOKEN.encode())

    def do_POST(self):
        if not self._autorizado():
            return self._json(401, {"erro": "falta o cabeçalho X-Gemeo-Token certo"})
        if urlsplit(self.path).path == "/reiniciar":     # troca de modo da simulação: o gêmeo recomeça do zero
            try:
                corpo = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
                hora = None if corpo.get("hora") in (None, "") else float(corpo["hora"])
            except (ValueError, TypeError, AttributeError):
                return self._json(400, {"erro": "JSON inválido"})
            with TRAVA:
                GEMEO.__init__()
                if hora is not None:                       # a hora da partida: o relógio do dia já começa certo
                    GEMEO.relogio.k_nascer = 1 - ((hora - 6) / 24 % 1) * PASSOS_DIA   # (o sol ainda o reacerta)
                ler_contexto(GEMEO)
            log("reiniciado: filtros, relógio do dia e contadores do zero")
            return self._json(200, {"ok": True})
        if urlsplit(self.path).path != "/notify":
            return self._json(404, {"erro": "use /notify ou /reiniciar"})
        try:
            corpo = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
        except ValueError:
            return self._json(400, {"erro": "JSON inválido"})
        dados = corpo.get("data") if isinstance(corpo, dict) else None
        if not isinstance(dados, list):
            return self._json(400, {"erro": "esperava {\"data\": [...]}, como o Orion manda"})
        self._json(204, None)                              # responde logo: o Orion não espera o modelo
        for z in dados:
            if not isinstance(z, dict) or z.get("id") != NO_ID:
                continue
            with TRAVA:
                try:
                    comandos = GEMEO.passo(z)
                except Exception as erro:                  # uma medida estranha não derruba o gêmeo
                    log("medida ignorada:", repr(erro))
                    continue
                for cmd, motivo in comandos:
                    comandar(cmd, motivo)
                if GEMEO.saida:
                    publicar(GEMEO)

    def do_GET(self):
        url = urlsplit(self.path)
        if url.path == "/estado":
            with TRAVA:
                return self._json(200, {"id": GEMEO_ID, "medida": GEMEO.ultima_medida, "limites": GEMEO.lim,
                                        "limites_invalidos": GEMEO.limites_invalidos,
                                        "media_fora": GEMEO.media_fora, **GEMEO.saida})
        if url.path == "/e-se":
            q = {k: v[0] for k, v in parse_qs(url.query).items()}
            dias = numero_texto(q.pop("dias", "1"))
            if dias is None or any(k in GEMEO.lim and numero_texto(v) is None for k, v in q.items()):
                return self._json(400, {"erro": "dias e os limites precisam ser números (ex.: /e-se?dias=2&fanOnTemperature=26)"})
            with TRAVA:
                return self._json(200, GEMEO.e_se(q, min(max(dias, 0.1), 7)))
        if url.path == "/saude":
            return self._json(200, {"ok": True, "amostras": GEMEO.amostras})
        return self._json(404, {"erro": "use /estado, /e-se ou /saude"})

    def _json(self, status, corpo):
        bruto = b"" if corpo is None else json.dumps(corpo, ensure_ascii=False).encode()
        self.send_response(status)
        if corpo is not None:
            self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(bruto)))
        self.end_headers()
        if bruto:
            self.wfile.write(bruto)

    def log_message(self, formato, *args):
        pass


def numero_texto(texto):
    """Número vindo da URL; None se não for (\"abc\", nan, inf)."""
    try:
        valor = float(texto)
    except ValueError:
        return None
    return valor if math.isfinite(valor) else None


def manter_contexto():
    """De minuto em minuto: relê limites e clima; garante a subscrição (o Orion pode ter reiniciado)."""
    while True:
        try:
            with TRAVA:
                ler_contexto(GEMEO)
            garantir_subscricao()
        except OSError as erro:
            log("Orion indisponível:", erro)
        except Exception as erro:                          # nada de errado no Orion pode matar esta linha
            log("contexto ignorado nesta volta:", repr(erro))
        time.sleep(60)


if __name__ == "__main__":
    if not TOKEN:
        raise SystemExit("falta GEMEO_TOKEN (fiware/.env): rode python3 estufa/seguranca/criar_env.py")
    log(f"gêmeo em :{PORTA} · Orion {ORION} · tenant {TENANT['fiware-service']} · "
        f"cada medida = {DT / 60:.0f} min simulados · {'COMANDA' if COMANDA else 'só observa (sombra)'}")
    threading.Thread(target=manter_contexto, daemon=True).start()
    ThreadingHTTPServer(("0.0.0.0", PORTA), Servico).serve_forever()
