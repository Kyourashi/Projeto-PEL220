"""
============================================================================
 PEL220 - Projeto do grupo: estufa agrícola inteligente (cultura: alface)
----------------------------------------------------------------------------
 ESP32 SIMULADA DA ESTUFA (nó urn:ngsi-ld:Device:ESP32-001).

 Faz em software o que o nó da estufa faz em hardware, no mesmo contrato
 MQTT do provisionamento (modelo-dados/provisionamento/dispositivo.json):

   medidas    publica  /json/<chave>/<device_id>/attrs
                       {"t": 23.4, "h": 0.72, "v": 0.81, "m": 38.5, "l": 21500, "e": 31600,
                        "a": 492.3, "q": 0.0, "f": "OFF", "p": "OFF", "i": "OFF", "n": "OFF",
                        "r": 0, "c": 0.04, "k": 0.0, "fc": "OK", "pc": "OK", "ic": "OK", "nc": "OK"}
   comandos   assina   /<chave>/<device_id>/cmd
                       {"fanOn": ""} · {"pumpOn": ""} · {"lampOn": ""} · {"mistOn": ""} (e os ...Off)
   resultado  publica  /json/<chave>/<device_id>/cmdexe
                       {"fanOn": "OK - ventilador ligado"}

   t  temperatura do ar (°C, DHT22)            m  umidade do solo (%, capacitivo)
   h  umidade relativa do ar (0 a 1, DHT22)    l  luz dentro, na altura das plantas (lx, BH1750 em 0x23)
   v  déficit de pressão de vapor (kPa),       e  luz lá fora, no teto (lx, BH1750 em 0x5C)
      calculado na placa a partir de t e h     a  água na caixa (L): ultrassom na tampa,
   f  relé do ventilador (ON/OFF)                 convertido em litros na placa
   p  relé da bomba da aspersão (ON/OFF)       q  vazão depois da bomba (L/min):
   i  relé das lâmpadas LED (ON/OFF)              medidor de vazão de pulsos (efeito Hall)
   n  relé da bomba da nebulização (ON/OFF)

 Sensor colateral de cada acionador (realimentação: o relé manda, o sensor confirma):
   r  rotação do ventilador (rpm): tacômetro Hall no eixo        ventilador ok  <=>  (f = ON) == (r > LIMIAR_RPM)
   q  vazão depois da bomba da aspersão (L/min, o mesmo de cima) bomba ok       <=>  (p = ON) == (q > LIMIAR_VAZAO)
   c  corrente das lâmpadas (A): ACS712 na fase do circuito LED  lâmpadas ok    <=>  (i = ON) == (c > LIMIAR_CORRENTE)
   k  pressão na linha da nebulização (bar): transdutor 0-10 bar nebulização ok <=>  (n = ON) == (k > LIMIAR_PRESSAO)
   fc pc ic nc  a comparação, a cada medida: "OK" se relé e sensor batem, "FALHA" se não
   (relé ligado e motor parado: queimado, disjuntor, correia; ou relé desligado e carga girando: contato colado).
 Só na simulada: POST /falha {"acionador": "fan|pump|lamp|mist", "ativa": true} trava a carga (o relé liga,
 mas o motor não gira, a água não corre, a lâmpada não acende); "ativa": false conserta. GET /falha lista.

 Dois BH1750 no mesmo barramento I2C: o pino ADDR escolhe o endereço
 (0x23 ou 0x5C). O de dentro mede o que a planta recebe (sol + lâmpadas,
 para o DLI); o do teto mede só o sol e decide as lâmpadas. Se a regra
 usasse o sensor de dentro, as lâmpadas acesas o fariam desligá-las.

 Caixa d'água (cilíndrica, premissa): o ultrassom mede a distância d até a
 água; com H = distância do sensor ao fundo e A = área da seção,
   a = 1000 · A · (H - d)       litros (A em m², H e d em m)
 Medidor de vazão: K pulsos por litro (folha de dados do sensor); com n pulsos
 no intervalo Δt (s),
   q = 60 · n / (K · Δt)        L/min

 O DHT22 entrega a umidade em %; o firmware divide por 100, porque o modelo
 de dados usa relativeHumidity de 0 a 1 (como o Smart Data Model).

 VPD pela equação de Tetens (a mesma da FAO-56), com t e h já arredondados,
 para quem lê o histórico poder refazer a conta:
   e_s = 0,6108 · exp(17,27 · t / (t + 237,3))     pressão de saturação, kPa
   v   = e_s · (1 - h)

 Regra local (na borda), com histerese — os limites da AgriGreenhouse:
   ventilador  liga com t >= LIGA_VENT     e desliga com t <= DESLIGA_VENT
   bomba       liga com m <= LIGA_BOMBA    e desliga com m >= DESLIGA_BOMBA
   lâmpadas    ligam com e <= LIGA_LUZ     e desligam com e >= DESLIGA_LUZ;
               de noite (e < NOITE_LUX), desligadas: só completam o dia
   nebulização liga com v >= LIGA_NEBLINA  e desliga com v <= DESLIGA_NEBLINA
   proteção    bomba bloqueada com a < CAIXA_MINIMA, até a >= CAIXA_RETOMA,
               para não rodar a seco; vale também para o comando manual
 Fora da faixa, a regra manda no relé a cada leitura. Entre os dois limites,
 ela não mexe: ali, um comando manual vale.

 Física simplificada, com UM relógio simulado, para o painel de 30 minutos
 mostrar vários dias e vários ciclos:
   - um dia de 24 h dura PERIODO_LUZ segundos de verdade: a compressão é
     86 400 / PERIODO_LUZ (72 com 1 200 s), e cada medida vale
     DT_SIM = INTERVALO × compressão segundos simulados (5 s → 6 min). Com o
     tau de 15 min da estufa ventilada, o tempo de subida (2,2 tau = 33 min)
     tem 5,5 amostras: dentro das 4 a 10 da regra de controle digital (Aula 2).
     Tudo usa esse relógio: calor, solo, água, boia e névoa (antes a água
     corria em minutos de verdade e o resto em tempo simulado);
   - luz: metade do dia com sol, metade de noite; ao meio-dia, lá fora, chega
     a PICO_LUX, menos as nuvens (ruído); dentro chega TRANSMISSAO dessa luz,
     mais LAMPADA_LUX com as lâmpadas; o BH1750 satura em 65 535 lx;
   - temperatura de fora: a média é a temperatura REAL agora (clima-externo,
     Open-Meteo; sem ele, TEMP_FORA_PADRAO), mais o ciclo do dia simulado
     (± AMPLITUDE_FORA: frio de madrugada, máximo no meio da tarde);
   - calor: o balanço de energia da Aula 2, C dT/dt = K (T_fora - T) + S(t),
     com tau = C/K = 39 min fechada e 15 min ventilada (K maior pela renovação
     de ar). Cada passo é a solução exata dessa equação com S constante:
     T tende a T_fora + S/K, com S/K = 1,5 °C + 12 °C ao sol pleno fechada e
     o mesmo S dividido pelo K maior ventilada (x 15/39); a névoa tira 2,5 °C.
     Ventilar não esfria abaixo de fora: num dia quente, o ventilador não dá
     conta, e a névoa ajuda (a "prova vira requisito de projeto", Aula 2);
   - a umidade do ar muda devagar: cai com o calor, o sol e a ventilação,
     e sobe com o solo úmido, com a água da aspersão e com a névoa;
   - solo: balanço de água em litros na camada que o sensor vê (AREA_CANTEIROS
     × PROF_SOLO). Entra a água da aspersão que chega à terra (EFICIENCIA);
     sai a evapotranspiração (mm/dia: cresce com o sol e com o VPD); acima da
     capacidade de campo (CAPACIDADE_CAMPO), o excesso drena;
   - a bomba tira VAZAO_LPM da caixa e a névoa, NEBLINA_LPM; a boia repõe
     BOIA_LPM até encher. Com a caixa baixa, a bomba só dá o que há.

 Variáveis de ambiente (padrão entre parênteses):
   DEVICE_ID (estufa001)  APIKEY (estufa)  MQTT_HOST (mosquitto)  MQTT_PORT (1883)
   MQTT_USUARIO e MQTT_SENHA (vazios: anônimo; o broker da estufa exige os dois, estufa/mosquitto/acl)
   MQTT_CA (vazio: sem TLS): o certificado da CA; com ele, a conexão é TLS e o broker tem de provar
     quem é (a estufa usa 8883 e /tls/ca.crt: a senha não passa em claro, risco R2)
   INTERVALO (5) s · LIGA_VENT (24) · DESLIGA_VENT (22) · LIGA_BOMBA (30)
   DESLIGA_BOMBA (45) · LIGA_LUZ (15000) lx · DESLIGA_LUZ (20000) lx · NOITE_LUX (500) lx
   LIGA_NEBLINA (1.25) kPa · DESLIGA_NEBLINA (0.95) kPa
   PERIODO_LUZ (1200) s · PICO_LUX (50000) lx · TRANSMISSAO (0.68) · LAMPADA_LUX (5400) lx
   CAIXA_LITROS (500) · VAZAO_LPM (18) · BOIA_LPM (3) · NEBLINA_LPM (1)
   CAIXA_MINIMA (100) · CAIXA_RETOMA (150) · CAIXA_INICIAL (vazio: sorteada entre 92 e 98 %)
   ACELERACAO (1): modo demonstração, a mesma simulação N vezes mais rápida (bash estufa/demo.sh)
   CLIMA_URL (http://clima-externo:3010/health) · TEMP_FORA_PADRAO (20) °C · AMPLITUDE_FORA (6) °C
   AREA_CANTEIROS (25.2) m² · PROF_SOLO (0.08) m · EFICIENCIA (0.85) · CAPACIDADE_CAMPO (50) %
   VENT_RPM (1450) · LAMPADA_W (2000) W em 220 V · NEBLINA_BAR (4) bar
   LIMIAR_RPM (300) · LIMIAR_VAZAO (0.5) L/min · LIMIAR_CORRENTE (1) A · LIMIAR_PRESSAO (2) bar
============================================================================
"""

import json
import math
import os
import random
import threading
import time
import urllib.request
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import paho.mqtt.client as mqtt

# ---------------------------------------------------------------------------
# 1. Configuração
# ---------------------------------------------------------------------------
DEVICE_ID = os.getenv("DEVICE_ID", "estufa001")
CHAVE = os.getenv("APIKEY", "estufa")
BROKER = os.getenv("MQTT_HOST", "mosquitto")
PORTA = int(os.getenv("MQTT_PORT", "1883"))
USUARIO = os.getenv("MQTT_USUARIO", "")                 # o broker da estufa exige senha (estufa/mosquitto/acl)
SENHA = os.getenv("MQTT_SENHA", "")
CA = os.getenv("MQTT_CA", "")                          # com a CA, TLS (estufa/certificados/gerar.sh)
INTERVALO = float(os.getenv("INTERVALO", "5"))          # o DHT22 real exige no mínimo 2 s
LIGA_VENT = float(os.getenv("LIGA_VENT", "24"))
DESLIGA_VENT = float(os.getenv("DESLIGA_VENT", "22"))
LIGA_BOMBA = float(os.getenv("LIGA_BOMBA", "30"))
DESLIGA_BOMBA = float(os.getenv("DESLIGA_BOMBA", "45"))
LIGA_LUZ = float(os.getenv("LIGA_LUZ", "15000"))         # luz lá fora, no teto
DESLIGA_LUZ = float(os.getenv("DESLIGA_LUZ", "20000"))
NOITE_LUX = float(os.getenv("NOITE_LUX", "500"))         # abaixo disso é noite (premissa)
LIGA_NEBLINA = float(os.getenv("LIGA_NEBLINA", "1.25"))  # VPD, kPa
DESLIGA_NEBLINA = float(os.getenv("DESLIGA_NEBLINA", "0.95"))
PERIODO_LUZ = float(os.getenv("PERIODO_LUZ", "1200"))
# Modo demonstração: a mesma simulação, N vezes mais rápida. Cada passo continua valendo INTERVALO
# segundos simulados (a física não muda); só o relógio de verdade anda N vezes mais depressa:
# publica a cada INTERVALO/N s e o dia dura PERIODO_LUZ/N s. Use: bash estufa/demo.sh
ACELERACAO = max(float(os.getenv("ACELERACAO", "1") or 1), 0.1)
PICO_LUX = float(os.getenv("PICO_LUX", "50000"))         # sol ao meio-dia, lá fora (premissa)
TRANSMISSAO = float(os.getenv("TRANSMISSAO", "0.68"))    # fração da luz de fora que chega dentro (premissa)
LAMPADA_LUX = float(os.getenv("LAMPADA_LUX", "5400"))    # luz das lâmpadas no sensor de dentro (premissa)
FIM_DE_ESCALA_BH1750 = 65535                            # 16 bits, 1 lx por contagem
CAIXA_LITROS = float(os.getenv("CAIXA_LITROS", "500"))   # capacidade da caixa d'água
CAIXA_MINIMA = float(os.getenv("CAIXA_MINIMA", "100"))   # bomba bloqueada daqui para baixo (irrigationMinTankVolume)
CAIXA_RETOMA = float(os.getenv("CAIXA_RETOMA", "150"))   # ...até a caixa voltar a este nível (premissa)
CAIXA_INICIAL = os.getenv("CAIXA_INICIAL", "")           # litros no começo; vazio = sorteado
VAZAO_LPM = float(os.getenv("VAZAO_LPM", "18"))          # aspersão: 12 aspersores × 90 L/h (premissa)
BOIA_LPM = float(os.getenv("BOIA_LPM", "3"))             # reposição pela boia, da rede (premissa)
NEBLINA_LPM = float(os.getenv("NEBLINA_LPM", "1"))       # 10 nebulizadores × 6 L/h (premissa)
CLIMA_URL = os.getenv("CLIMA_URL", "http://clima-externo:3010/health")   # temperatura real lá fora (Open-Meteo)
TEMP_FORA_PADRAO = float(os.getenv("TEMP_FORA_PADRAO", "20"))   # °C, sem o clima-externo no ar
AMPLITUDE_FORA = float(os.getenv("AMPLITUDE_FORA", "6"))   # °C: meia amplitude do ciclo diário lá fora (a da Aula 2)
AREA_CANTEIROS = float(os.getenv("AREA_CANTEIROS", "25.2"))  # m²: 3 canteiros de 8,4 × 1,0 m
PROF_SOLO = float(os.getenv("PROF_SOLO", "0.08"))         # m: camada que o sensor capacitivo vê (premissa)
EFICIENCIA = float(os.getenv("EFICIENCIA", "0.85"))       # fração da água da aspersão que chega à terra (premissa)
CAPACIDADE_CAMPO = float(os.getenv("CAPACIDADE_CAMPO", "50"))   # %: acima disso a água drena (premissa)
VENT_RPM = float(os.getenv("VENT_RPM", "1450"))           # rotação nominal do exaustor (premissa)
LAMPADA_W = float(os.getenv("LAMPADA_W", "2000"))         # potência das lâmpadas LED, em 220 V (premissa)
NEBLINA_BAR = float(os.getenv("NEBLINA_BAR", "4"))        # pressão de trabalho dos bicos de névoa (premissa)
LIMIAR_RPM = float(os.getenv("LIMIAR_RPM", "300"))        # acima disso o ventilador está girando
LIMIAR_VAZAO = float(os.getenv("LIMIAR_VAZAO", "0.5"))    # L/min: acima disso a água está correndo
LIMIAR_CORRENTE = float(os.getenv("LIMIAR_CORRENTE", "1"))  # A: acima disso as lâmpadas estão acesas
LIMIAR_PRESSAO = float(os.getenv("LIMIAR_PRESSAO", "2"))  # bar: acima disso a linha da névoa está pressurizada

# Um relógio só: um dia de 24 h dura PERIODO_LUZ s, então cada medida vale DT_SIM s simulados.
COMPRESSAO = 86400 / PERIODO_LUZ                         # 72 com o dia de 1 200 s
DT_SIM = INTERVALO * COMPRESSAO                          # 360 s = 6 min simulados por medida
MIN_SIM = DT_SIM / 60                                    # minutos simulados por medida (para as vazões em L/min)
L_POR_PONTO = AREA_CANTEIROS * PROF_SOLO * 10            # L de água para 1 ponto (%) de umidade do solo
TAU_FECHADA, TAU_VENTILADA = 39 * 60, 15 * 60            # s: tau = C/K da estufa do curso (Aula 2)
RAZAO_K = TAU_VENTILADA / TAU_FECHADA                    # K_fechada / K_ventilada: o mesmo S esquenta menos

TOPICO_MEDIDAS = f"/json/{CHAVE}/{DEVICE_ID}/attrs"
TOPICO_COMANDOS = f"/{CHAVE}/{DEVICE_ID}/cmd"
TOPICO_RESULTADO = f"/json/{CHAVE}/{DEVICE_ID}/cmdexe"

# ---------------------------------------------------------------------------
# 2. "Hardware" simulado
# ---------------------------------------------------------------------------
SOLO_INICIAL = os.getenv("SOLO_INICIAL", "")             # % no começo; vazio = sorteado
HORA_INICIAL = os.getenv("HORA_INICIAL", "")             # hora simulada da partida; vazio = 6 h (nascer do sol)


def partida(solo_ini="", caixa_ini="", hora=""):
    """A placa ligando: tudo desligado (estado seguro) e o ar sorteado; solo, caixa e hora sorteados ou os
    pedidos. Roda ao ligar e a cada troca de modo (seletor das páginas 3D e SVG, ou bash estufa/demo.sh)."""
    global inicio, temperatura, umidade, solo, caixa, vazao, ventilador, bomba, bomba_bloqueada, lampadas, neblina
    global partida_em, hora_partida
    h = 6.0 if hora in (None, "") else float(hora)    # o sol nasce às 6 h e se põe às 18 h
    partida_em, hora_partida = time.time(), h            # o relógio simulado: hora h neste instante
    inicio = time.time() - ((h - 6) / 24 % 1) * PERIODO_LUZ / ACELERACAO
    temperatura = random.uniform(20.5, 22.5)
    umidade = random.uniform(0.76, 0.82)                 # umidade relativa do ar, de 0 a 1
    solo = float(solo_ini) if solo_ini not in (None, "") else random.uniform(36.0, 42.0)
    caixa = float(caixa_ini) if caixa_ini not in (None, "") else CAIXA_LITROS * random.uniform(0.92, 0.98)
    vazao = 0.0                                          # L/min no cano depois da bomba
    ventilador = bomba = lampadas = neblina = False      # estado seguro: tudo começa desligado
    bomba_bloqueada = False                              # proteção: caixa no mínimo


partida(SOLO_INICIAL, CAIXA_INICIAL, HORA_INICIAL)
falhas = set()                                          # cargas travadas de propósito (POST /falha); sobrevive à partida
RELES = {"fan": ("ventilador", "ventilador ligado", "ventilador desligado"),
         "pump": ("bomba", "bomba ligada", "bomba desligada"),
         "lamp": ("lampadas", "lâmpadas ligadas", "lâmpadas desligadas"),
         "mist": ("neblina", "nebulização ligada", "nebulização desligada")}


def carga(nome):
    """A carga de fato funcionando: o relé ligado E a carga sem falha (o que a física e os sensores veem)."""
    return bool(globals()[RELES[nome][0]]) and nome not in falhas


def vazao_agora():
    """O medidor de vazão agora: a água só corre com a bomba de fato girando (e com água na caixa)."""
    if not carga("pump"):
        return 0.0
    return min(VAZAO_LPM * random.uniform(0.97, 1.03), caixa / MIN_SIM + BOIA_LPM)


def fase_do_dia():
    """Fase do dia simulado, em radianos: 0 = nascer do sol, pi/2 = meio-dia, pi = pôr do sol."""
    return 2 * math.pi * (time.time() - inicio) * ACELERACAO / PERIODO_LUZ


def luz_de_fora():
    """Luz no teto, em lux: sol na primeira metade do 'dia', noite na segunda."""
    sol = max(math.sin(fase_do_dia()), 0.0)             # seno negativo = noite
    return PICO_LUX * sol * random.uniform(0.85, 1.0)     # nuvens


temp_fora_media = TEMP_FORA_PADRAO                      # °C: a temperatura real lá fora, quando houver
proxima_consulta = 0.0


def atualizar_temp_real():
    """A média do dia lá fora é a temperatura REAL agora (clima-externo, Open-Meteo), a cada 5 min."""
    global temp_fora_media, proxima_consulta
    if time.time() < proxima_consulta:
        return
    proxima_consulta = time.time() + 300
    try:
        with urllib.request.urlopen(CLIMA_URL, timeout=2) as resposta:
            real = float(json.load(resposta)["clima"]["temperature"])
        if abs(real - temp_fora_media) >= 0.05:
            print(f"clima   -> temperatura real lá fora: {real:.1f} °C (média do dia simulado)", flush=True)
        temp_fora_media = real
    except (OSError, ValueError, KeyError, TypeError):
        pass                                            # sem o clima-externo: fica a última (ou o padrão)


def temp_de_fora():
    """Temperatura lá fora: a média real mais o ciclo do dia simulado (mínima de madrugada, máxima à tarde)."""
    return temp_fora_media + AMPLITUDE_FORA * math.sin(fase_do_dia() - math.pi / 3)


def bh1750(lux):
    """O que o sensor entrega: lux inteiro, de 0 ao fim de escala."""
    return int(min(max(lux, 0.0), FIM_DE_ESCALA_BH1750))


def passo_fisico(fora):
    """Avança a física da estufa em uma medida: DT_SIM segundos simulados, num relógio só."""
    global temperatura, umidade, solo, caixa, vazao
    luz = fora / PICO_LUX                               # 0 à noite, ~1 ao meio-dia
    t_fora = temp_de_fora()
    ventilador, neblina = carga("fan"), carga("mist")   # o que de fato funciona, não só o relé

    # calor: a estufa tende a um equilíbrio com fora, mais depressa com o ventilador ligado
    if ventilador:
        alvo, tau = t_fora + (1.5 + 12.0 * luz) * RAZAO_K, TAU_VENTILADA   # mesmo S, K maior
    else:
        alvo, tau = t_fora + 1.5 + 12.0 * luz, TAU_FECHADA                 # T_fora + S/K
    alvo -= 2.5 if neblina else 0.0                     # a névoa evapora e esfria o ar
    temperatura += (1 - math.exp(-DT_SIM / tau)) * (alvo - temperatura) + random.uniform(-0.12, 0.12)

    alvo_ur = (74 - 1.8 * (temperatura - 25) + 0.5 * (solo - 37.5) - 20 * luz
               - (8 if ventilador else 0) + 8 * vazao / VAZAO_LPM + (18 if neblina else 0)) / 100
    umidade += 0.15 * (alvo_ur - umidade)               # o ar muda devagar

    # água: a caixa e a boia limitam o que a bomba e a névoa conseguem tirar neste passo
    disponivel = caixa / MIN_SIM + BOIA_LPM               # L/min que a caixa e a boia dão neste passo
    vazao = vazao_agora()
    nevoa = min(NEBLINA_LPM, disponivel - vazao) if neblina else 0.0
    caixa = min(max(caixa + (BOIA_LPM - vazao - nevoa) * MIN_SIM, 0.0), CAIXA_LITROS)

    # solo: balanço em litros na camada que o sensor vê (1 ponto = L_POR_PONTO litros)
    vpd = calcular_vpd(temperatura, umidade)
    et_mm_dia = 1.5 + 12.0 * luz + 3.0 * max(vpd - 0.8, 0.0)   # evapotranspiração: sol e ar seco (premissa)
    entra = vazao * MIN_SIM * EFICIENCIA                # L que chegam à terra
    sai = et_mm_dia * AREA_CANTEIROS * DT_SIM / 86400   # 1 mm em 1 m² = 1 L
    solo += (entra - sai) / L_POR_PONTO
    if solo > CAPACIDADE_CAMPO:
        solo -= 0.5 * (solo - CAPACIDADE_CAMPO)         # acima da capacidade de campo, a água drena
    solo = min(max(solo + random.uniform(-0.05, 0.05), 5.0), 80.0)


def ler_umidade_ar():
    """Umidade relativa de 0 a 1 (o DHT22 dá %, o firmware divide por 100)."""
    return min(max(umidade + random.uniform(-0.01, 0.01), 0.30), 0.95)


def calcular_vpd(t, ur):
    """Déficit de pressão de vapor em kPa (Tetens/FAO-56). t em °C, ur de 0 a 1."""
    e_s = 0.6108 * math.exp(17.27 * t / (t + 237.3))
    return e_s * (1 - ur)


def regra_local(fora, vpd):
    """Histerese na borda: fora da faixa, manda no relé; entre os limites, não mexe."""
    global ventilador, bomba, bomba_bloqueada, lampadas, neblina
    if temperatura >= LIGA_VENT and not ventilador:
        ventilador = True
        print(f"regra   -> ventilador ON  (t = {temperatura:.1f} °C)", flush=True)
    elif temperatura <= DESLIGA_VENT and ventilador:
        ventilador = False
        print(f"regra   -> ventilador OFF (t = {temperatura:.1f} °C)", flush=True)
    if caixa < CAIXA_MINIMA and not bomba_bloqueada:
        bomba_bloqueada = True
        print(f"proteção -> bomba bloqueada (caixa = {caixa:.0f} L)", flush=True)
    elif caixa >= CAIXA_RETOMA and bomba_bloqueada:
        bomba_bloqueada = False
        print(f"proteção -> bomba liberada (caixa = {caixa:.0f} L)", flush=True)
    if bomba_bloqueada:
        if bomba:
            bomba = False
            print(f"regra   -> bomba OFF (caixa abaixo do mínimo, {caixa:.0f} L)", flush=True)
    elif solo <= LIGA_BOMBA and not bomba:
        bomba = True
        print(f"regra   -> bomba ON  (m = {solo:.1f} %)", flush=True)
    elif solo >= DESLIGA_BOMBA and bomba:
        bomba = False
        print(f"regra   -> bomba OFF (m = {solo:.1f} %)", flush=True)
    noite = fora < NOITE_LUX
    if lampadas and (noite or fora >= DESLIGA_LUZ):
        lampadas = False
        print(f"regra   -> lâmpadas OFF (e = {fora:.0f} lx)", flush=True)
    elif not lampadas and not noite and fora <= LIGA_LUZ:
        lampadas = True
        print(f"regra   -> lâmpadas ON  (e = {fora:.0f} lx)", flush=True)
    if vpd >= LIGA_NEBLINA and not neblina:
        neblina = True
        print(f"regra   -> nebulização ON  (v = {vpd:.2f} kPa)", flush=True)
    elif vpd <= DESLIGA_NEBLINA and neblina:
        neblina = False
        print(f"regra   -> nebulização OFF (v = {vpd:.2f} kPa)", flush=True)


def sensores():
    """Os sensores colaterais agora: rotação, corrente e pressão; a vazão vem do medidor (vazao)."""
    rpm = VENT_RPM * random.uniform(0.98, 1.02) if carga("fan") else 0.0
    amperes = (LAMPADA_W / 220 * random.uniform(0.97, 1.03) if carga("lamp") else 0.0) + random.uniform(0.0, 0.08)
    bar = NEBLINA_BAR * random.uniform(0.96, 1.04) if carga("mist") else random.uniform(0.0, 0.05)
    return {"r": int(round(rpm)), "q": round(vazao, 1), "c": round(amperes, 2), "k": round(bar, 2)}


CONFERE = {"fan": ("f", "r", LIMIAR_RPM, "fc"), "pump": ("p", "q", LIMIAR_VAZAO, "pc"),
           "lamp": ("i", "c", LIMIAR_CORRENTE, "ic"), "mist": ("n", "k", LIMIAR_PRESSAO, "nc")}


def estados():
    """Relés, sensores colaterais e a conferência de cada acionador: OK se relé e sensor batem."""
    liga = lambda x: "ON" if x else "OFF"
    e = {"f": liga(ventilador), "p": liga(bomba), "i": liga(lampadas), "n": liga(neblina)}
    e.update(sensores())
    for nome, (rele, sensor, limiar, chave) in CONFERE.items():
        e[chave] = "OK" if (e[rele] == "ON") == (e[sensor] > limiar) else "FALHA"
    return e


avisadas = set()                                        # falhas já escritas no log (uma linha por falha)


def avisar_falhas(e):
    for nome, (rele, sensor, limiar, chave) in CONFERE.items():
        if e[chave] == "FALHA" and nome not in avisadas:
            avisadas.add(nome)
            print(f"FALHA   -> {nome}: relé {e[rele]}, sensor {sensor} = {e[sensor]} (limiar {limiar:g})", flush=True)
        elif e[chave] == "OK" and nome in avisadas:
            avisadas.discard(nome)
            print(f"conferido -> {nome}: relé e sensor batem de novo", flush=True)


def executar(comando):
    """Aciona um relé e devolve o texto do resultado (vai para <comando>_info).

    O Orion recusa < > " ' = ; ( ) nos valores: o texto não pode tê-los.
    """
    global vazao
    if comando == "pumpOn" and bomba_bloqueada:
        return "ERRO - caixa abaixo do mínimo, bomba bloqueada"
    for prefixo, (variavel, ligado, desligado) in RELES.items():
        if comando in (prefixo + "On", prefixo + "Off"):
            liga = comando.endswith("On")
            globals()[variavel] = liga
            vazao = vazao_agora()                       # o medidor de vazão responde na hora
            return "OK - " + (ligado if liga else desligado)
    return "ERRO - comando desconhecido"


# ---------------------------------------------------------------------------
# 3. MQTT
# ---------------------------------------------------------------------------
def publicar(cliente, medida):
    # "z": o instante do envio, em ms desde 1970 (publishedAt no Orion). Com ele, quem recebe a
    # notificação mede a latência nó → Orion → consumidor (estufa/experimentos/latencia.py).
    # Na placa real, o relógio vem do NTP (configTime); aqui, do relógio do host, o mesmo de todos.
    medida = {**medida, "z": int(time.time() * 1000)}
    cliente.publish(TOPICO_MEDIDAS, json.dumps(medida))   # números SEM aspas
    print("medida  ->", TOPICO_MEDIDAS, medida, flush=True)


def ao_conectar(cliente, userdata, flags, reason_code, properties):
    print(f"Conectada a {BROKER}:{PORTA} ({reason_code})", flush=True)
    if reason_code.is_failure:                          # senha errada ou usuário sem permissão
        print("O broker recusou a conexão: confira MQTT_USUARIO e MQTT_SENHA (estufa/mosquitto)", flush=True)
        return
    cliente.subscribe(TOPICO_COMANDOS)
    print("Escutando", TOPICO_COMANDOS, flush=True)


def ao_receber(cliente, userdata, msg):
    try:
        comandos = json.loads(msg.payload)
    except ValueError:
        print("Mensagem ignorada (não é JSON):", msg.payload, flush=True)
        return
    print("comando <-", TOPICO_COMANDOS, comandos, flush=True)
    for comando in comandos:
        resultado = {comando: executar(comando)}
        cliente.publish(TOPICO_RESULTADO, json.dumps(resultado))
        print("cmdexe  ->", TOPICO_RESULTADO, resultado, flush=True)
    e = estados()
    avisar_falhas(e)
    publicar(cliente, e)                                  # o novo estado é uma medida comum


# ---------------------------------------------------------------------------
# 3b. Controle da simulação (só na ESP32 SIMULADA; a placa real não tem)
# ---------------------------------------------------------------------------
# O seletor de modo das páginas 3D e SVG (pelo estufa-3d) e o bash estufa/demo.sh trocam o modo aqui, sem
# recriar o contêiner: POST /simulacao {"modo", "aceleracao", "solo", "caixa", "hora", "atraso"}. A placa
# recomeça do estado de partida; com "atraso", fica muda esse tempo antes (o modo tudo apresenta a estufa).
# A porta só existe na rede interna do Docker: o compose não a publica.
CONTROLE_PORTA = int(os.getenv("CONTROLE_PORTA", "8081"))
modo = os.getenv("MODO_SIMULACAO", "") or ("normal" if ACELERACAO == 1 else "demo")
modo_desde = datetime.now(timezone.utc).isoformat(timespec="milliseconds")
pedido = None
esperando = False                                    # no atraso do pedido, a placa está muda
acordar = threading.Event()                             # interrompe a espera entre medidas


def numero(valor, minimo, maximo):
    """None se vier vazio; senão, o número dentro da faixa (ValueError se não for número)."""
    return None if valor in (None, "") else min(max(float(valor), minimo), maximo)


class Controle(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path.split("?")[0] == "/falha":
            return self._json(200, {"falhas": sorted(falhas), "acionadores": list(RELES)})
        if self.path.split("?")[0] != "/simulacao":
            return self._json(404, {"erro": "use /simulacao ou /falha"})
        self._json(200, {"modo": modo, "desde": modo_desde, "aceleracao": ACELERACAO, "religando": pedido is not None or esperando,
                         "dia_s": round(PERIODO_LUZ / ACELERACAO, 2), "medida_s": round(INTERVALO / ACELERACAO, 3),
                         "partida": datetime.fromtimestamp(partida_em, timezone.utc).isoformat(timespec="milliseconds"),
                         "hora_partida": hora_partida, "falhas": sorted(falhas)})

    def do_POST(self):
        global modo, modo_desde, pedido
        if self.path.split("?")[0] == "/falha":
            return self._falha()
        if self.path.split("?")[0] != "/simulacao":
            return self._json(404, {"erro": "use /simulacao ou /falha"})
        try:
            corpo = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
            novo = {"aceleracao": numero(corpo.get("aceleracao"), 1, 20) or 1.0,
                    "solo": numero(corpo.get("solo"), 5, 80), "caixa": numero(corpo.get("caixa"), 0, CAIXA_LITROS),
                    "hora": numero(corpo.get("hora"), 0, 24), "atraso": numero(corpo.get("atraso"), 0, 60) or 0.0}
        except (ValueError, TypeError, AttributeError):
            return self._json(400, {"erro": "JSON inválido ou valor que não é número"})
        modo = "".join(c for c in str(corpo.get("modo") or "personalizado") if c.isalnum())[:20] or "personalizado"
        modo_desde = datetime.now(timezone.utc).isoformat(timespec="milliseconds")
        pedido = novo
        acordar.set()                                   # não espera o fim do intervalo atual
        self._json(202, {"modo": modo, "desde": modo_desde, **novo})

    def _falha(self):
        """Trava (ou conserta) uma carga: o relé obedece, mas o motor, a água ou a lâmpada não."""
        global vazao
        try:
            corpo = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
            nome, ativa = corpo.get("acionador"), bool(corpo.get("ativa", True))
        except (ValueError, TypeError, AttributeError):
            return self._json(400, {"erro": "JSON inválido"})
        if nome == "todos" and not ativa:
            falhas.clear()
        elif nome not in RELES:
            return self._json(400, {"erro": f"acionador deve ser um de {list(RELES)} (ou todos, para consertar)"})
        elif ativa:
            falhas.add(nome)
        else:
            falhas.discard(nome)
        print(f"simulação -> falhas forçadas: {sorted(falhas) or 'nenhuma'}", flush=True)
        vazao = vazao_agora()
        e = estados()
        avisar_falhas(e)
        publicar(cliente, e)                            # a tela vê a falha (ou o conserto) na hora
        self._json(200, {"falhas": sorted(falhas)})

    def _json(self, status, corpo):
        bruto = json.dumps(corpo, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(bruto)))
        self.end_headers()
        self.wfile.write(bruto)

    def log_message(self, formato, *args):
        pass


def aplicar_pedido():
    """Troca de modo: espera o atraso (muda), ajusta a aceleração e recomeça do estado de partida."""
    global pedido, ACELERACAO, esperando
    p, pedido = pedido, None
    if p["atraso"]:
        print(f"simulação -> modo {modo}: a placa religa em {p['atraso']:.0f} s", flush=True)
        acordar.clear()
        esperando = True
        interrompido = acordar.wait(p["atraso"]) and pedido
        esperando = False
        if interrompido:                              # outro pedido no meio da espera: vale o novo
            return
    ACELERACAO = p["aceleracao"]
    partida(p["solo"], p["caixa"], p["hora"])
    print(f"simulação -> modo {modo}: {ACELERACAO:g}x (um dia em {PERIODO_LUZ / ACELERACAO:.0f} s), "
          f"solo {solo:.1f} %, caixa {caixa:.0f} L, partida às {p['hora'] if p['hora'] is not None else 6:g} h", flush=True)


# ---------------------------------------------------------------------------
# 4. Laço principal
# ---------------------------------------------------------------------------
cliente = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=f"{DEVICE_ID}-{os.getpid()}")
# Quando o broker cai, o paho dobra a espera entre tentativas até 120 s: depois de 1 min fora,
# a placa levava ~20 s para voltar (E6). Até 5 s, o intervalo entre medidas, ela volta na medida seguinte.
cliente.reconnect_delay_set(min_delay=1, max_delay=5)
cliente.on_connect = ao_conectar
cliente.on_message = ao_receber
if USUARIO:
    cliente.username_pw_set(USUARIO, SENHA)
if CA:                                                  # TLS 1.2+, conferindo o certificado e o nome do broker
    cliente.tls_set(ca_certs=CA)

while True:                                             # o broker pode subir depois da placa
    try:
        cliente.connect(BROKER, PORTA, keepalive=60)
        break
    except OSError as erro:
        print("Broker indisponível, nova tentativa em 3 s:", erro, flush=True)
        time.sleep(3)

cliente.loop_start()                                    # a rede roda à parte; o laço só mede
threading.Thread(target=ThreadingHTTPServer(("0.0.0.0", CONTROLE_PORTA), Controle).serve_forever, daemon=True).start()
print(f"controle da simulação em :{CONTROLE_PORTA} (POST /simulacao) · modo {modo}", flush=True)
print(f"relógio simulado: cada medida vale {DT_SIM / 60:.0f} min (compressão {COMPRESSAO:.0f}x); "
      f"1 ponto de umidade do solo = {L_POR_PONTO:.1f} L", flush=True)
if ACELERACAO != 1:
    print(f"MODO DEMONSTRAÇÃO: tempo {ACELERACAO:g}x mais rápido (um dia simulado em "
          f"{PERIODO_LUZ / ACELERACAO:.0f} s, medida a cada {INTERVALO / ACELERACAO:.2f} s)", flush=True)
try:
    while True:
        if pedido:                                      # troca de modo pedida pelo seletor ou pelo demo.sh
            aplicar_pedido()
            continue
        atualizar_temp_real()
        fora = luz_de_fora()
        passo_fisico(fora)
        t = round(temperatura, 1)
        h = round(ler_umidade_ar(), 2)
        v = round(calcular_vpd(t, h), 2)
        regra_local(fora, v)
        vazao = vazao_agora()                           # a regra pode ter mexido na bomba agora
        dentro = TRANSMISSAO * fora + (LAMPADA_LUX if carga("lamp") else 0.0)
        medida = {"t": t, "h": h, "v": v, "m": round(solo, 1), "l": bh1750(dentro), "e": bh1750(fora),
                  "a": round(min(max(caixa + random.uniform(-1.5, 1.5), 0.0), CAIXA_LITROS), 1)}
        medida.update(estados())                        # relés, sensores colaterais (q, r, c, k) e a conferência
        avisar_falhas(medida)
        publicar(cliente, medida)
        acordar.wait(INTERVALO / ACELERACAO)            # acorda antes se o modo mudar
        acordar.clear()
except KeyboardInterrupt:
    print("Encerrando a ESP32 simulada da estufa.", flush=True)
finally:
    cliente.loop_stop()
    cliente.disconnect()
