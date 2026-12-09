# Dispositivos: o nó ESP32-001

Este documento corresponde à camada de borda do artigo (Seção III). O nó deste projeto é **simulado** (`estufa/esp32_estufa/esp32_estufa.py`), mas usa o mesmo contrato MQTT da placa real: trocar a simulação pela placa não muda nada da plataforma. A física da simulação e as fontes de cada número estão no [README da estufa](../estufa/README.md).

## Sensores

| Chave | Atributo NGSI | Unidade (UN/CEFACT) | Sensor | Faixa e erro | Observação |
|---|---|---|---|---|---|
| `t` | `temperature` | °C (CEL) | DHT22 | −40 a 80 °C, ±0,5 °C | |
| `h` | `relativeHumidity` | 0 a 1 (C62) | DHT22 | 0 a 100 %, ±2 a 5 % | o firmware divide por 100 |
| `v` | `vaporPressureDeficit` | kPa (KPA) | calculado na placa | — | Tetens (FAO-56), a partir de `t` e `h` |
| `m` | `soilMoisture` | % (P1) | solo capacitivo v1.2 | calibrado seco/encharcado | |
| `l` | `illuminance` | lx (LUX) | BH1750 em 0x23, na altura das plantas | 1 a 65.535 lx, ±20 % | sol + lâmpadas (DLI) |
| `e` | `outdoorIlluminance` | lx (LUX) | BH1750 em 0x5C, no teto | idem | decide as lâmpadas |
| `a` | `tankWaterVolume` | L (LTR) | ultrassom JSN-SR04T na tampa da caixa | 20 a 600 cm, zona cega de 20 cm | convertido em litros na placa |
| `q` | `waterFlow` | L/min (L2) | YF-S201 (Hall) depois da bomba | 1 a 30 L/min, ±10 %, 450 pulsos/L | também é o colateral da bomba |

## Acionadores e sensores colaterais

O relé manda; o colateral confirma ([ADR 005](decisoes/005-sensores-colaterais.md)). A cada medida, a ESP32 compara os dois e publica `OK` ou `FALHA`.

| Acionador | Carga (premissa) | Relé | Colateral | Confere | OK quando |
|---|---|---|---|---|---|
| Ventilador | exaustor J&D 30", 541 W, ~1.450 rpm | `f` → `fanState` | tacômetro Hall no eixo: `r` → `fanSpeed` (rpm) | `fc` → `fanCheck` | (f = ON) ⇔ (r > 300 rpm) |
| Aspersão | bomba Ferrari IDB-50, 750 W | `p` → `pumpState` | medidor de vazão: `q` → `waterFlow` | `pc` → `pumpCheck` | (p = ON) ⇔ (q > 0,5 L/min) |
| Lâmpadas | LED, 2.000 W | `i` → `lampState` | ACS712-20A na fase: `c` → `lampCurrent` (A) | `ic` → `lampCheck` | (i = ON) ⇔ (c > 1 A) |
| Nebulização | bomba de diafragma 12 V, 48 W, 4,8 bar | `n` → `mistState` | transdutor 0–10 bar: `k` → `mistPressure` (bar) | `nc` → `mistCheck` | (n = ON) ⇔ (k > 2 bar) |

As cargas AC (ventilador, bomba e lâmpadas) passam por um contator. O relé da placa só comanda a bobina do contator.

## Pinagem sugerida (ESP32 DevKit V1)

> **Sugestão, não montada.** O nó é simulado; esta pinagem mostra que os sensores cabem numa ESP32 sem conflito. Ela evita os pinos de *strapping* (0, 2, 12, 15) e usa só o ADC1 nas entradas analógicas, porque o ADC2 não funciona com o Wi-Fi ligado.

| Pino | Ligação | Cuidado |
|---|---|---|
| GPIO4 | DHT22 (dados) | pull-up de 10 kΩ para 3,3 V |
| GPIO21 / GPIO22 | I2C SDA / SCL, os dois BH1750 | ADDR em GND (0x23) e em 3,3 V (0x5C) |
| GPIO34 (ADC1) | solo capacitivo | só entrada |
| GPIO5 / GPIO18 | JSN-SR04T TRIG / ECHO | alimentado em 5 V, o ECHO precisa de divisor para 3,3 V |
| GPIO19 | YF-S201 (pulsos, interrupção) | divisor se alimentado em 5 V |
| GPIO23 | tacômetro Hall (A3144, coletor aberto) | pull-up para 3,3 V; interrupção |
| GPIO35 (ADC1) | ACS712 (saída 0–5 V, 2,5 V em zero) | divisor 2:1; calibrar o zero e o ganho |
| GPIO32 (ADC1) | transdutor de pressão (0,5–4,5 V) | divisor 2:1 |
| GPIO25, 26, 27, 33 | relés: ventilador, bomba, lâmpadas, névoa | módulo com optoacoplador; nível ativo baixo |

## Contrato MQTT

| Sentido | Tópico | Payload | Quem pode (ACL) |
|---|---|---|---|
| medidas | `/json/estufa/estufa001/attrs` | `{"t":23.4,"h":0.72,"v":0.81,"m":38.5,…,"fc":"OK","z":1765112345678}` | só `estufa001` escreve; `iotagent` e `monitor` leem |
| comandos | `/estufa/estufa001/cmd` | `{"pumpOn":""}` (e `fanOn`, `lampOn`, `mistOn` e os `…Off`) | só `iotagent` escreve; `estufa001` lê |
| resposta | `/json/estufa/estufa001/cmdexe` | `{"pumpOn":"OK - bomba ligada"}` ou `"ERRO - caixa abaixo do mínimo, bomba bloqueada"` | só `estufa001` escreve |

- `z` (`publishedAt`, ms desde 1970, C26) é a hora em que a placa publicou. Ele serve para medir a latência (E1) e exige o relógio da placa sincronizado por NTP.
- O mapeamento das chaves curtas está em `modelo-dados/provisionamento/dispositivo.json`; a tabela completa está em [`modelo-dados/README.md`](../modelo-dados/README.md).
- A conexão é **MQTT sobre TLS, na porta 8883**: a placa confere o certificado do broker com o `ca.crt` da CA do laboratório (`MQTT_CA`) e entra como `estufa001`, com a senha em `MQTT_SENHA` ([ADR 004](decisoes/004-broker-com-senha-e-acl.md)). Na placa real, o mesmo `ca.crt` vai gravado no firmware (`WiFiClientSecure::setCACert` no Arduino).
- A cadência é uma medida a cada 5 s, que equivale a 6 min simulados (RNF5).

## Real × simulado

| Parte | Neste projeto | Na placa real |
|---|---|---|
| Física da estufa (calor, água, luz) | modelo da Aula 2 no simulador | o ambiente |
| Clima de fora | **real** (Open-Meteo, São Bernardo do Campo) | o ambiente |
| Leitura dos sensores | modelo + ruído | drivers DHT, I2C, ADC, interrupções |
| Regras de histerese, proteção da bomba, conferência | **o mesmo algoritmo** que iria no firmware | firmware |
| MQTT com TLS, tópicos, ACL e senha | **real** | real (mbedTLS na ESP32) |
| Falha de acionador | forçada por `POST /falha` ou pelos botões "Forçar falha" | acontece |
