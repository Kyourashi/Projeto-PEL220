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
| gêmeo, todo o histórico até 10/12/2026 | 18.764 | **0,21 °C** | 0,14 °C | 0,54 °C |
| persistência, idem | 19.128 | 1,04 °C | 1,00 °C | 2,50 °C |

O gêmeo erra cerca de um quinto do que erra a persistência: com cerca de 1.000 previsões em 7 de dezembro de 2026, e de novo com cerca de 19.000 em 10 de dezembro ([`convergencia-2026-12-10.txt`](../estufa/experimentos/resultados/convergencia-2026-12-10.txt)). O erro é maior que os 0,11 °C do teste sem Docker porque aqui o modo da simulação foi trocado várias vezes (cada troca recomeça os filtros) e o clima de fora é o real. A conta está em `estufa/experimentos/persistencia.py`.

**Limitação que precisa estar no artigo:** o modelo do gêmeo tem a mesma estrutura da física simulada (com parâmetros nominais), então essa validação é favorável. Com a placa real, o viés e o fator de ET passam a carregar o erro de modelo de verdade.

## É um gêmeo digital? As três réguas da Aula 10

A Aula 10 julga um sistema por três réguas, e "nível sem evidência não conta". Aqui, cada linha aponta um número medido.

### A · Pela norma (ISO/IEC 30173:2023, 3.1.1)

| Exigência | Evidência medida | Atende? |
|---|---|---|
| representação digital | modelo térmico e de água (2 filtros de Kalman), autômato dos relés, entidade `DigitalTwin:Estufa-001`, estufa 3D e histórico | sim |
| de uma entidade-alvo | a estufa de alface de 50 m²; a planta entra pela evapotranspiração. O nó é simulado: vale para o laboratório | sim |
| conexões de dados, nos dois sentidos | MQTT (TLS) e NGSI v2. Físico → digital: subscrição, a cada medida. Digital → físico: `fanOn`, `pumpOn`, `mistOn`, com o estado do relé como confirmação | sim |
| convergência | estimativa × medida recebida: REQM de **0,083 °C** na temperatura e **0,118 %** na umidade do solo (n ≈ 23.700 pares, viés ≈ 0; `convergencia.py`) | sim |
| a uma taxa apropriada | uma medida a cada 5 s (6 min simulados), da ESP32 ao Orion em 31 ms (mediana, E1). A decisão mais rápida, o ventilador, olha 12 min à frente: duas medidas. O tempo de subida da estufa (≈ 33 min) tem 5,5 amostras | sim, para decisões de minutos |

Pela norma, é um gêmeo digital de uma estufa simulada, para decisões de minutos (ventilar, irrigar, nebulizar).

### B · Pelo fluxo de dados (Kritzinger et al., 2018)

Quem é sombra ou gêmeo é o **modo de operação**, não o programa (tabela da Classificação, acima). Com `GEMEO_COMANDA=1`, o padrão, é **gêmeo**: os dois sentidos são automáticos. Com `GEMEO_COMANDA=0`, é **sombra**: o físico → digital continua automático, o gêmeo prevê e acusa, mas nenhum comando sai. O painel (Grafana) sozinho é uma sombra.

### C · Pela maturidade (Ristvej et al., 2026)

Os critérios de cada nível seguem os da Aula 10.

| Nível | Atende? | Evidência | O que falta |
|---|---|---|---|
| 0 · Preparação | sim | o problema definido: alface, 18 a 23 °C e VPD de 0,45 a 1,25 kPa ([arquitetura](arquitetura.md)) | — |
| 1 · Conceituação | sim | modelo térmico, balanço de água do solo e da caixa, estufa 3D/SVG | — |
| 2 · Descritivo | sim | medida a cada 5 s, no Orion em 31 ms (mediana); a página mostra a idade de cada dado e "—" quando não há medida | — |
| 3 · Diagnóstico | sim | 1.523 de 1.523 falhas dos acionadores percebidas pelos colaterais, 0 alarmes falsos em 1.750 medidas (E5); o portão rejeita o salto falso (A7); anomalias de vazão e de aspersão sem efeito | deriva lenta e sensor travado (abaixo) |
| 4 · Preditivo | sim | previsão de 1 h e 24 h, **com faixa de incerteza** (metadado `uncertainty`); 0,21 °C de erro médio, contra 1,04 °C da persistência (n ≈ 19.000) | previsão do tempo lá fora: o modelo usa o ciclo típico do dia, não uma previsão meteorológica |
| 5 · Otimização | **não** | o `/e-se` compara cenários (horas acima de 24 °C, água, energia), mas não declara um objetivo nem recomenda | objetivo declarado (ex.: menos energia com a temperatura na faixa), recomendação e benefício medido |
| 6 · Autônomo | **parcial** | os comandos saem sozinhos (`commandsSent`, `commandsConfirmed`); controle de acesso (TLS, ACL, token, portas locais: 28 de 28); estado seguro: sem o gêmeo e sem a rede, a regra da borda segue (16 ações em 60 s, E6); registro de quem comandou (log do broker por usuário, `lastDecision`) | aprender com os dados; o nó real |

**Demonstrado: nível 4, com o 6 em parte.** O nível 5 não conta: há cenários, mas sem objetivo nem recomendação.

**TRL 4:** o sistema integrado funciona em laboratório, com o nó simulado. O TRL 5 pede a ESP32 real na estufa (ou numa maquete).

### D · As três perguntas do canvas

| Pergunta | Resposta, com evidência |
|---|---|
| **Como saberemos que o gêmeo errou?** | Ele confere a si mesmo: a cada medida publica `forecastError1h`, a previsão feita há 1 h contra a medida de agora, e o erro é comparado com a persistência (0,21 × 1,04 °C). Um comando só conta como confirmado quando o estado do relé muda (`commandsConfirmed`). A inovação do Kalman fora de 6σ vira medida rejeitada (`rejectedMeasurements`). |
| **O que acontece se o gêmeo sair do ar?** | A estufa continua protegida: a regra com histerese roda na ESP32 ([ADR 002](decisoes/002-onde-decidir.md)). Sem o broker inteiro, a borda fez 16 ações em 60 s, e a ESP32 reconectou 1,6 s depois da volta (E6). Perde-se a antecipação (o ventilador liga no limite, não antes) e a previsão. |
| **Quem pode mandar comandos pelo gêmeo?** | No broker, só o usuário `iotagent` publica comandos (ACL, A2 e A6). O Orion só atende este computador (A8). O gêmeo só aceita `/notify` e `/reiniciar` com o token, que o Orion manda pela subscrição (A14 a A16). |

### O que ele percebe, e o que não percebe

| Situação | Percebe? | Como, ou por que não |
|---|---|---|
| acionador que não obedece (ventilador, bomba, lâmpadas, névoa) | sim, a qualquer hora | o sensor colateral de cada carga (tacômetro, vazão, corrente, pressão) contradiz o relé: 1.523 de 1.523 (E5). Não depende de a estufa reagir, então funciona também de madrugada, onde o modelo sozinho não separaria as hipóteses |
| medida falsa com salto (ou pico do sensor) | sim | o portão rejeita o que o modelo não explica (A7) |
| aspersão sem efeito, vazamento, bomba entupida | sim | o solo e a caixa não respondem como o modelo prevê |
| limite inválido no Orion (texto no lugar de número) | sim | o gêmeo segue com o anterior e acusa em `limites_invalidos` (testado em 10/12/2026) |
| deriva lenta do sensor de temperatura | **não** | o estado de viés do Kalman foi feito para absorver o que o modelo não explica: ele absorve também a deriva |
| sensor travado (o mesmo valor sempre) | **não testado** | a ESP32 simulada não tem essa falha; o portão só pega um salto |

### E · A lacuna mais grave, e como fechá-la

A deriva lenta do sensor de temperatura passa despercebida, e ela desloca toda decisão de ventilar. Para fechá-la: um segundo sensor de temperatura, de outro tipo, ao lado do DHT22 (por exemplo, um DS18B20, que a arquitetura ainda não tem), e um teste de consistência entre os dois, com o viés do Kalman limitado a uma faixa física. Para medir que fechou: injetar na ESP32 simulada uma deriva de 0,5 °C/h, como a Aula 10, e contar em quantas partidas o gêmeo acusa, e em quanto tempo, com 0 alarmes falsos nas partidas sem deriva.

### As seis armadilhas da Aula 10, conferidas neste sistema

| Armadilha | Aqui |
|---|---|
| o 3D que engana | evitada: a cena mostra o que o sensor colateral diz, não o relé (`conferencia` em `app.js`); com a carga travada, aparece "FALHA · relé ON" |
| zero no lugar de nada | evitada: sem medida, a página mostra "—" e a idade da última medida |
| a hora emprestada | evitada: o relógio do gêmeo anda com as medidas e se acerta pelo sol (BH1750); sem medida, ele não decide |
| regra sem validação | **encontrada e corrigida em 10/12/2026:** um limite em texto no Orion derrubava a leitura do contexto. Agora fica de fora e é acusado |
| modo que se perde | evitada: o modo comanda/sombra é configuração do Compose (`GEMEO_COMANDA`), não memória |
| teste do caminho feliz | evitada: 28 testes de ataque, falhas forçadas (E5) e queda do broker (E6). Mesmo assim, a revisão externa achou o `/notify` aberto e o `TimeInstant` sem fuso, já corrigidos |

## Normas e definições

A ISO/IEC 30173:2023 define o gêmeo como a "representação digital de uma entidade-alvo com conexões de dados que permitem a convergência entre os estados físico e digital a uma taxa de sincronização apropriada". A tabela "Da definição à implementação" do [README da estufa](../estufa/README.md#o-gêmeo-digital-marco-da-aula-9) liga cada parte da definição ao sistema, e o mapeamento das cinco dimensões (Tao et al., 2019) também está lá.
