# Gêmeo digital da estufa

Este documento corresponde à Seção V do artigo e ao critério 5 da rubrica. O detalhe de cada passo, com os comandos para reproduzir, está em [`estufa/README.md` → O gêmeo digital](../estufa/README.md#o-gêmeo-digital-marco-da-aula-9). O código é `estufa/gemeo/gemeo.py` (só biblioteca padrão).

## Canvas

| | |
|---|---|
| **Entidade-alvo** | a estufa de alface de 50 m² (`urn:ngsi-ld:AgriGreenhouse:001`), medida pela `Device:ESP32-001` |
| **Pergunta que o gêmeo responde** | "a estufa vai sair da faixa na próxima hora, e o que fazer antes?" |
| **Representação digital** | modelo térmico (`C·dT/dt = K·(T_fora − T) + S(t)`, Aula 2) + balanço de água do solo e da caixa + autômato dos relés; publicado como `urn:ngsi-ld:DigitalTwin:Estufa-001` |
| **Físico → digital** | subscrição do Orion: `POST http://gemeo:3004/notify` a cada medida, sem *throttling* ([ADR 006](decisoes/006-consumidor-por-subscricao.md)) |
| **Digital → físico** | `PATCH` no Orion com `fanOn`, `pumpOn` e `mistOn`; o IoT Agent publica por MQTT e a ESP32 confirma pelo estado do relé |
| **Taxa de sincronização** | uma medida a cada 5 s, que equivale a 6 min simulados |
| **Serviços** | previsão de 1 h e 24 h com incerteza, anomalias, comandos antecipados, cenários "e se" (`/e-se`) |
| **Onde roda** | névoa: um contêiner ao lado da plataforma; a proteção fica na borda ([ADR 002](decisoes/002-onde-decidir.md)) |

## Classificação (Kritzinger et al., 2018)

| Classe | Físico → digital | Digital → físico | Na estufa |
|---|---|---|---|
| Modelo | manual | manual | — |
| Sombra | automático | manual | `GEMEO_COMANDA=0`: o gêmeo só observa e prevê |
| **Gêmeo** | **automático** | **automático** | **`GEMEO_COMANDA=1` (o padrão)**: o gêmeo manda os comandos sozinho |

Evidência do fluxo automático nos dois sentidos:
- **físico → digital:** a subscrição *Gemeo digital: medidas da ESP32* aparece como `active` no `/diagrama`, com o contador de notificações subindo;
- **digital → físico:** no estado do gêmeo, `commandsSent` e `commandsConfirmed` (`curl localhost:3004/estado`). Um comando só conta como confirmado quando o estado do relé informado pela ESP32 muda.

O mesmo sistema roda nas duas classes. O E3 ([`experimentos.md`](experimentos.md)) compara sombra × gêmeo com a mesma semente.

## Modelo e sincronização

- **Estados estimados:** dois filtros de Kalman de 2 estados, um para [temperatura, viés de calor] e outro para [umidade do solo, fator de evapotranspiração]. O viés absorve o que o modelo não vê; o fator de ET ajusta a secagem.
- **Ruído de medida:** o R do Kalman é a **precisão** do DHT22 (0,15 °C). A exatidão (±0,5 °C) não melhora com filtro (Aula 3). O gêmeo publica a incerteza como atributo e como metadado `uncertainty`.
- **Por que essa taxa:** com τ = 15 min (estufa ventilada), o tempo de subida (2,2 τ ≈ 33 min) tem **5,5 amostras**, dentro das 4 a 10 por subida da Aula 2 (RNF5). A decisão mais rápida, o ventilador, olha 12 min à frente: duas medidas.
- **Entrega "pelo menos uma vez" (Aula 5):** a notificação repetida é descartada pelo `TimeInstant`; um buraco vira só predição; uma parada de mais de 60 s reinicia os filtros.

## Validação

A previsão é validada com dados **que não entraram no ajuste**: a previsão feita há 1 h é comparada com a medida de agora, que o filtro ainda não tinha visto quando previu.

| Métrica | Atributo | Resultado (4 dias simulados, primeiro descartado) |
|---|---|---|
| erro médio absoluto da previsão de 1 h, temperatura | `forecastMae1h` | 0,11 °C (média de fora 17,3 °C) e 0,13 a 0,15 °C (20 °C) |
| com 10 % das notificações perdidas | — | 0,28 °C (contra 0,09 °C sem perda, na mesma semente) |
| detecção de falha | anomalias | bomba entupida, ventilador quebrado e vazamento detectados; nenhum alarme falso sem falha |

**Linha de base: persistência** ("daqui a 1 h, a temperatura está igual a agora"), que é o que o painel diria sem o gêmeo. Ela foi calculada no mesmo histórico do MySQL, só nos trechos em tempo normal (5 s por medida, 10 medidas = 1 h simulada), com a pilha no ar e o clima de fora real:

| Previsão de 1 h da temperatura | n | Erro médio absoluto | Mediana | p95 |
|---|---|---|---|---|
| gêmeo (`forecastError1h`) | 987 | **0,22 °C** | 0,14 °C | 0,79 °C |
| persistência | 1015 | 1,02 °C | 0,90 °C | 2,10 °C |

O gêmeo erra cerca de um quinto do que erra a persistência (cerca de 1.000 previsões, em 7 de dezembro de 2026). O erro é maior que os 0,11 °C do teste sem Docker porque aqui o modo da simulação foi trocado várias vezes (cada troca recomeça os filtros) e o clima de fora é o real. A conta está em `estufa/experimentos/persistencia.py`.

**Limitação que precisa estar no artigo:** o modelo do gêmeo tem a mesma estrutura da física simulada (com parâmetros nominais), então essa validação é favorável. Com a placa real, o viés e o fator de ET passam a carregar o erro de modelo de verdade.

## Maturidade

Escala de Ristvej et al. (2026, Tabela 1): sete níveis, de 0 a 6. Eles a propõem para um gêmeo de enchentes, mas os critérios de cada nível são gerais. Se o professor exigir a escala do `aula09-gemeo-digital/maturidade.md`, troque os níveis e mantenha a evidência de cada linha.

| Nível (Ristvej et al., 2026) | O que exige | Atende? | Evidência |
|---|---|---|---|
| 0 · Preparação | o problema e a necessidade estão definidos | sim | alface em estufa: 18 a 23 °C e VPD de 0,45 a 1,25 kPa ([arquitetura](arquitetura.md)) |
| 1 · Conceituação | um modelo virtual dos ativos e do ambiente | sim | modelo térmico `C·dT/dt = K·(T_fora − T) + S(t)`, balanço de água do solo e da caixa, estufa 3D/SVG |
| 2 · Desenvolvimento, descritivo | dados dos sensores chegam ao digital em tempo real, com frequência definida | sim | Orion atualizado a cada medida; da ESP32 ao aviso do Orion, mediana de 28 ms e p95 de 55 ms ([E1](experimentos.md)) |
| 3 · Diagnóstico integrativo | ligação síncrona, histórico e detecção de anomalias | sim | histórico no Cygnus/MySQL; anomalias (inovação > 3σ, vazão baixa, aspersão sem efeito); colaterais `*Check` = FALHA, com todas as falhas detectadas e nenhum alarme falso ([E5](experimentos.md), [ADR 005](decisoes/005-sensores-colaterais.md)) |
| 4 · Preditivo | prevê estados futuros a partir do histórico e do tempo real | sim | previsão de 1 h e 24 h com incerteza; erro médio de 1 h de 0,22 °C, contra 1,02 °C da persistência |
| 5 · Otimização | análise prescritiva: explora cenários e recomenda ações | **parcial** | `/e-se` compara cenários com outros limites (horas acima de 24 °C, água, energia), mas não escolhe nem otimiza (o MPC é da Aula 10) |
| 6 · Autônomo | aprende com os dados, decide e age sozinho, integrado às partes interessadas | não | os comandos antecipados seguem regras fixas sobre a previsão, sem aprendizado, e o nó é simulado |

**Nível 4, com parte do 5.**

**TRL 4:** o sistema integrado funciona em laboratório, com o nó simulado. O TRL 5 pede a ESP32 real na estufa (ou numa maquete).

## Normas e definições

A ISO/IEC 30173:2023 define o gêmeo como a "representação digital de uma entidade-alvo com conexões de dados que permitem a convergência entre os estados físico e digital a uma taxa de sincronização apropriada". A tabela "Da definição à implementação" do [README da estufa](../estufa/README.md#o-gêmeo-digital-marco-da-aula-9) liga cada parte da definição ao sistema, e o mapeamento das cinco dimensões (Tao et al., 2019) também está lá.
