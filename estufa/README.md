# Painel da estufa — marco da Aula 8 (25/11)

O marco pede três itens:
1. três perguntas que o painel responde, e para quem;
2. a visualização escolhida para cada uma;
3. a consulta SQL de cada painel.

**Critério de pronto:** o painel mostra dados **do próprio grupo**, gravados pelo Cygnus a partir de uma subscrição **que o grupo criou**, **sem throttling**.

**Cultura:** alface. As faixas do painel e os limites do controle são os da alface ([as decisões e de onde vem cada número](#as-decisões-da-cultura-e-de-onde-vem-cada-número)).

| Peça | Onde |
|---|---|
| Nó da estufa (ESP32 simulada) | `esp32_estufa/`, no tenant `estufa`: publica `t`, `h`, `v`, `m`, `l`, `e`, `a`, `q`, `f`, `p`, `i`, `n` e responde aos comandos |
| Clima externo | `gravador_clima/`: a cada 15 min, copia o `clima-externo` da Base para a `WeatherObserved:FEI` |
| Subscrições do grupo | criadas por `configurar.py`: **"Historico da estufa para o Cygnus"** e **"Clima externo para o Cygnus"** |
| Histórico | MySQL, banco `estufa`: tabelas `` `urn_ngsi-ld_Device_ESP32-001_Device` `` e `` `urn_ngsi-ld_WeatherObserved_FEI_WeatherObserved` `` |
| Painel | `grafana/paineis/painel_estufa.json`, servido em `http://localhost:3002` pelo serviço `grafana-estufa` |
| Estufa em 3D | `estufa_3d/`, servida em `http://localhost:3003` pelo serviço `estufa-3d` |
| Diagrama ao vivo | `estufa_3d/web/diagrama.html`, em `http://localhost:3003/diagrama`: a arquitetura com os dados reais passando pelas setas (o diagrama estático está no [README principal](../README.md#como-funciona-diagrama)) |
| Serviços novos | `fiware/docker-compose.override.yml`; o `docker-compose.yml` da Base fica intacto |

![Painel da estufa](painel-estufa.png)

## A estufa em 3D: o "agora", como um gêmeo digital

O painel do Grafana mostra o **passado** (MySQL). A página `http://localhost:3003` mostra o **presente**, lido do Orion a cada 2 s (1 s no modo demonstração), numa estufa em 3D (Three.js) que gira com o mouse.

![Estufa em 3D](estufa-3d.png)

- **Sensores no lugar:** DHT22, sensor de solo, um BH1750 dentro e outro no teto, ultrassom na tampa da caixa d'água e medidor de vazão no cano da bomba, cada um com um ponto colorido pelas faixas da alface (as mesmas cores do painel).
- **Limites lidos do Orion:** as cores usam os limites da `AgriGreenhouse` (`fanOnTemperature`, `irrigationOnSoilMoisture`…). Se o grupo mudar um limite no Orion, a cena muda junto. A regra da ESP32 usa os do `docker-compose.override.yml`: o `configurar.py` (passo 1b) avisa se os dois ficarem diferentes.
- **Atuadores:**
  - os dois ventiladores, um no alto de cada oitão, giram quando `fanState = ON` (os dois no mesmo relé). Eles trabalham em par: o da frente, sobre a porta, puxa o ar de fora, e o do fundo joga o ar quente para fora. Ficam logo abaixo da cumeeira porque o ar quente sobe, e a porta fica fechada, então o ar atravessa a estufa de ponta a ponta. Linhas de corrente mostram esse caminho, como numa simulação de fluxo de ar: o ar entra pelo ventilador da frente, desce e se abre sobre os três canteiros, ondulando de leve, e se junta para sair pelo do fundo. Pulsos claros correm pelas linhas no sentido do ar;
  - uma névoa azulada bem leve mostra a umidade do ar: fica mais densa quanto maior a `relativeHumidity` do DHT22 (quase nada com 45 %, cheia com 90 %). A umidade sobe dos canteiros (a transpiração da alface) e da névoa dos bicos; com os ventiladores ligados, o ar úmido é levado para o fundo e sai pelo ventilador;
  - os 12 aspersores no alto jogam água nos canteiros quando `pumpState = ON`; a cor da terra segue o `soilMoisture`; o rótulo da bomba mostra a vazão medida, avisa se a bomba está ligada com menos de 12,5 L/min e mostra **Bloqueada** com a caixa abaixo do mínimo;
  - as lâmpadas LED acendem quando `lampState = ON` e iluminam os canteiros;
  - a névoa sai dos 10 bicos no alto e evapora quando `mistState = ON`.
- **Caixa d'água:** a água sobe e desce com o `tankWaterVolume`, e a cor segue a reserva: vermelho abaixo do mínimo da bomba (`irrigationMinTankVolume` = 100 L), laranja abaixo de 40 %.
- **Para ver a proteção da bomba:** o botão **Caixa baixa** (ou `bash estufa/demo.sh caixa`) começa com 40 L na caixa e o tempo 8x mais rápido. A bomba aparece **Bloqueada**, e um `pumpOn` responde `ERRO - caixa abaixo do mínimo, bomba bloqueada`; a boia repõe e a libera em 150 L. O botão **Normal** volta ao tempo normal.
- **Dia e noite:** a luz da cena segue o BH1750 do teto (`outdoorIlluminance`), que só vê o sol.
- **Cartões:** os mesmos da versão SVG, em duas colunas fixas nas laterais, cada um com uma linha até o objeto; a linha acompanha a câmera quando ela gira.
- **Lá fora:** a estação do lado de fora mostra a `WeatherObserved` gravada pelo `gravador-clima`.

**Como funciona:** o serviço `estufa-3d` (`estufa_3d/servidor.py`, só biblioteca padrão) serve a página e responde `GET /api/estado` com as entidades do tenant `estufa` em `keyValues` (e o modo da simulação). Também responde `POST /api/modo`, usado pelo seletor de modo. O navegador nunca fala com o Orion, então não é preciso abrir CORS nem expor a porta 1026. O three.js fica no repositório (`estufa_3d/web/vendor/`), sem depender de CDN.

**No Codespace:** aba **Portas** → **Adicionar Porta** → `3003`, se ela não estiver na lista. O `subir.sh` mostra o link no fim.

### Versão leve (SVG)

`http://localhost:3003/svg` mostra a mesma estufa em vista isométrica, desenhada em SVG, sem Three.js nem WebGL (≈ 27 KB contra ≈ 811 KB da 3D). Mesma cena das duas formas: dados, cores, limites, cartões, a caixa d'água na torre de madeira de 2,2 m (transparente para ver o nível) e o ângulo de cima. O 3D acrescenta só o que o SVG não tem: céu, sombras, gotas e névoa animadas e a câmera que gira. O link "Versão leve (SVG)" na página 3D leva até ela, e "Ver em 3D" volta. Arquivo: `estufa_3d/web/svg.html`.

### Modo da simulação: tudo acontecendo em poucos minutos

No tempo normal, um dia simulado dura 20 min e a aspersão liga a cada ~48 min (a cada ~2,4 dias simulados, como numa estufa de verdade). Para mostrar tudo numa apresentação, troque o modo no quadro **Modo da simulação**, no canto de baixo, à esquerda, das páginas 3D e SVG, ou pelo terminal:

| Botão | No terminal | O que faz |
|---|---|---|
| **Normal** | `bash estufa/demo.sh normal` | tempo normal: um dia em 20 min, uma medida a cada 5 s |
| **Demonstração** | `bash estufa/demo.sh` (ou `bash estufa/demo.sh 4`, de 1 a 20) | 8x: um dia em 150 s; o solo começa em 31 %, então a aspersão liga logo |
| **Caixa baixa** | `bash estufa/demo.sh caixa` | 8x com a caixa em 40 L: a bomba fica **Bloqueada** (não roda a seco) até a boia chegar a 150 L |
| **Tudo narrado** | `bash estufa/demo.sh tudo` (ou `tudo 3`, mais devagar) | um dia inteiro (4x, ~6 min) contado numa faixa no alto da página, para apresentar ou gravar (abaixo) |

**Como a troca funciona.** Nenhum contêiner é recriado. O botão faz `POST /api/modo` no servidor da página (`estufa-3d`), e o `demo.sh` faz o mesmo pedido. O servidor então:
1. pede o modo à ESP32 **simulada** por uma porta de controle interna (`POST /simulacao` na 8081, só na rede do Docker);
2. recomeça o gêmeo do zero (`POST /reiniciar`): filtros e contadores zerados, e o relógio do dia já na hora da partida do modo (o sol continua a acertá-lo).

A ESP32 recomeça do estado de partida do modo, com tudo desligado e a aceleração, o solo, a caixa e a hora do modo. O histórico no MySQL fica. A placa real não tem essa porta: com ela, o quadro some.

A caixa começa em 40 L, e não em 90 L, porque com 6 min por medida a boia põe 18 L por passo. Começando em 90 L, a caixa já passaria dos 100 L antes da primeira regra, e a proteção não apareceria. Com a bomba bloqueada, um `pumpOn` responde `ERRO - caixa abaixo do mínimo, bomba bloqueada`.

**Tudo narrado (para apresentar ou gravar um vídeo).** Mostra um dia inteiro, coisa por coisa, com uma faixa no alto das páginas 3D e SVG que conta cada acontecimento na ordem e o motivo:

- **o que aconteceu e por quê:** a medida contra o limite da `AgriGreenhouse` (ex.: "O ar chegou a 24,1 °C, acima de 24 °C: a regra local da ESP32 liga o ventilador") ou a previsão que levou o gêmeo a agir (ex.: "O gêmeo prevê o solo em 30 % em até 1 h: irriga antes de secar");
- **quem agiu**, num selo colorido: *ESP32 · regra local*, *ESP32 · proteção*, *Gêmeo digital · comando pelo Orion*, *Gêmeo digital · previsão* ou *anomalia*;
- **a hora simulada** de cada acontecimento e os dois anteriores, em letra menor.

O roteiro sai da própria física, sem nada forçado:
1. a faixa apresenta a estufa enquanto a ESP32 fica muda por 20 s;
2. a ESP32 liga às 2 h da manhã simuladas, com a caixa em 40 L (bomba bloqueada até a boia chegar a 150 L) e o solo em 31 %;
3. o gêmeo, recomeçado do zero, mostra a primeira previsão conferida depois de 1 h simulada;
4. ao longo do dia vêm o nascer do sol, as lâmpadas, a aspersão (antecipada pelo gêmeo), o ventilador, a névoa e o anoitecer;
5. no nascer do sol seguinte (~6 min) aparece o resumo do dia: acionamentos, comandos do gêmeo confirmados, anomalias e o erro da previsão.

A partir da segunda vez, o mesmo acontecimento aparece em versão curta. O narrador e o seletor são dois arquivos usados pelas duas páginas (`estufa_3d/web/narrador.js` e `modos.js`). Com `?tudo` no endereço, o narrador liga em qualquer modo.

**Velocidade e física.** É a mesma simulação: cada medida continua valendo 6 min simulados e a física não muda; só o relógio de verdade anda mais depressa (a ESP32 publica a cada 5/N s e o dia dura 1200/N s).
- **Na cena:** a 8x, a irrigação (24 min simulados, 4 medidas) dura ~2,5 s na tela. Por isso as páginas 3D e SVG leem o Orion a cada 0,5 s com o tempo acelerado (2 s no normal), para a narração não perder medidas, e mostram **MODO DEMONSTRAÇÃO: tempo acelerado** quando as medidas chegam com menos de 4 s entre si. Mesmo sem ver o jato, a irrigação aparece no solo (sobe para ~48 %) e na caixa (cai para ~140 L).
- **No Grafana:** o eixo é o relógio de verdade, então cabem N vezes mais ciclos na tela. O **DLI** não muda (é a média da luz); energia, água e tempo ligado continuam certos em tempo simulado (cada amostra vale 6 min).
- **No gêmeo:** ele conta medidas, não segundos.

O `bash estufa/subir.sh` também volta ao tempo normal.

## O gêmeo digital (marco da Aula 9)

O serviço `gemeo` (`estufa/gemeo/gemeo.py`, só biblioteca padrão) transforma o sistema de **sombra digital** em **gêmeo digital**. Até aqui, o dado ia sozinho do físico ao digital (ESP32 → Orion → painel), mas nada do digital voltava ao físico. Agora o gêmeo recebe cada medida, sincroniza um modelo próprio da estufa, prevê, detecta anomalias e **manda comandos à ESP32 pelo Orion**.

**Da definição à implementação.** A ISO/IEC 30173:2023 define o gêmeo como a "representação digital de uma entidade-alvo com conexões de dados que permitem a convergência entre os estados físico e digital a uma taxa de sincronização apropriada":

| Parte da definição | Na estufa |
|---|---|
| entidade-alvo | a estufa (`AgriGreenhouse:001`), medida pela ESP32 (`Device:ESP32-001`) |
| representação digital | o modelo térmico e hídrico **do gêmeo**, publicado no Orion como `urn:ngsi-ld:DigitalTwin:Estufa-001` (`controlledAsset` → a estufa, `refDevice` → a ESP32) |
| conexão físico → digital | a subscrição *Gemeo digital: medidas da ESP32*: o Orion faz `POST http://gemeo:3004/notify` a cada medida, sem throttling |
| convergência | dois filtros de Kalman de 2 estados corrigem o modelo a cada medida: [temperatura, viés de calor] e [umidade do solo, fator de evapotranspiração] |
| conexão digital → físico | comandos pelo Orion (`PATCH …/attrs` com `fanOn`, `pumpOn`, `mistOn`): o IoT Agent os publica por MQTT, e a ESP32 os executa e responde em `cmdexe` |
| taxa de sincronização apropriada | uma medida a cada 6 min simulados. Com as constantes de tempo da estufa do curso (τ = 39 min fechada e 15 min ventilada), o tempo de subida (≈ 2,2 τ) tem 5,5 a 14 amostras: dentro da regra de 4 a 10 por subida (Aula 2) no caso mais rápido, que é o que importa para o controle |

**Modelo, sombra ou gêmeo (Kritzinger et al., 2018).** O critério é a automação do fluxo nos dois sentidos. Com `GEMEO_COMANDA=1` (o padrão), o digital age sobre o físico: é o exemplo C da Aula 1 ("um modelo térmico sincronizado com sensores prevê a temperatura da próxima hora e liga o ventilador sozinho"). Com `GEMEO_COMANDA=0 docker compose up -d gemeo`, o gêmeo só observa e prevê, e o sistema volta a ser uma sombra: é o jeito de comparar os dois.

**As cinco dimensões (Tao et al., 2019).** O mapeamento abaixo segue o artigo de Tao et al. A classificação, a validação contra a persistência e a maturidade estão em [`docs/gemeo-digital.md`](../docs/gemeo-digital.md):

| Dimensão | Na estufa |
|---|---|
| entidade física | a estufa, a ESP32 com sensores e relés (simulada; a placa real entra no lugar) |
| entidade virtual | o modelo do gêmeo: balanço de energia, balanço de água do solo e da caixa, autômato dos relés |
| serviços | previsão de 1 h e 24 h, cenários "e se", anomalias, comandos antecipados, painel e cena 3D |
| dados | o estado no Orion (medidas, limites da estufa, saída do gêmeo) e o histórico no MySQL |
| conexões | MQTT e IoT Agent (ESP32 ↔ Orion), subscrições (Orion → gêmeo e Cygnus) e o `PATCH` de comandos (gêmeo → ESP32) |

**O que vem das outras aulas**

| Aula | O que pede | Como o gêmeo atende |
|---|---|---|
| 2 · modelo da estufa | `C·dT/dt = K·(T_fora − T) + S(t)`, C = 1 MJ/K, τ ≈ 39 min fechada e 15 min ventilada, amplitude de fora de 6 °C | a ESP32 simulada e o gêmeo usam esse modelo: o equilíbrio é `T_fora + S/K`, e ventilar multiplica `K` por 39/15 (o calor que sobra cai na mesma razão) |
| 2 · autômato híbrido | cada modo (relé ligado/desligado) tem sua dinâmica e seus **invariantes** | o gêmeo usa a dinâmica do modo de cada relé e acusa invariantes violados: bomba ligada com a caixa abaixo do mínimo, temperatura acima de 30 °C (`INVARIANTE_TMAX`) |
| 2 · borda × névoa | a regra que protege fica na borda, com autonomia | a histerese continua na ESP32; o gêmeo só antecipa dentro da faixa (tabela abaixo) |
| 3 · exatidão × precisão | o DHT22 tem ±0,5 °C; filtrar melhora a precisão, não corrige a veracidade; a incerteza do sensor deve aparecer no modelo de dados e no estimador | o R do Kalman é a **precisão** do DHT22 (dispersão de 0,15 °C), não a exatidão: o erro sistemático de até ±0,5 °C não some filtrando, e o viés de calor o absorve junto com o que falta no modelo. O gêmeo publica a incerteza do estimador: `temperatureUncertainty`, `temperatureForecast1hUncertainty`, `soilMoistureUncertainty` (1 desvio-padrão, também como metadado `uncertainty` no próprio atributo) |
| 5 · entrega "pelo menos uma vez" | o receptor tem de ser idempotente: descarta pelo instante ou pela sequência | notificação com `TimeInstant` igual ou mais antigo é descartada (`droppedNotifications`); um buraco entre medidas vira só predição (`lostMeasurements`); parada longa (> 60 s) recomeça os filtros |
| 6 · as três confirmações | o 204 do Orion só diz que encaminhou; `cmdexe` só diz que a placa respondeu; o estado é o que vale | o gêmeo conta um comando como **confirmado** só quando o estado do relé informado pela ESP32 muda (`commandsConfirmed`); se não mudar em 2 medidas, conta `commandsUnconfirmed` e acusa a anomalia |
| 8 · idade do dado | o painel mostra há quanto tempo chegou o último dado de cada fonte | o Stat *Idade do dado* ganhou o gêmeo: gêmeo parado = decisões velhas |

**Onde roda cada função (Aula 2).**

| Nível | Função | Por quê |
|---|---|---|
| borda (ESP32) | a histerese: fora da faixa, ela manda no relé | autonomia e prazo: protege mesmo sem a rede e sem o gêmeo |
| névoa (gêmeo) | estimação, previsão de 1 h e 24 h, anomalias e a decisão **antecipada, dentro da faixa**, onde a borda não mexe | precisa do modelo e do histórico; se cair, a borda continua |

**O que o gêmeo faz a cada medida**
1. **Confere a entrega:** descarta a notificação repetida e prevê sem corrigir nas medidas que faltaram.
2. **Sincroniza:** prediz o passo com o modelo (equilíbrio térmico com fora, ganho do sol, ventilador, névoa; balanço de água do solo) e corrige com a medida (Kalman). O viés de calor absorve o que o modelo não vê, e o fator de ET ajusta a secagem. O relógio do dia é estimado pela luz do teto, no nascer e no pôr do sol.
3. **Prevê:** roda o modelo 1 h e 24 h à frente, **em laço fechado com a regra da borda**, e publica a previsão da próxima hora (temperatura com a incerteza, solo e VPD), as horas até a próxima irrigação, os litros que ela vai levar e a caixa no fim dela.
4. **Valida:** compara a previsão feita há 1 h com a medida de agora (`forecastError1h`) e publica o erro médio (`forecastMae1h`) e a própria previsão feita para agora (`temperatureForecastedForNow`, `soilMoistureForecastedForNow`). O painel desenha essa previsão ao lado da medida sem deslocar o eixo, então a comparação vale no tempo normal e no modo demonstração.
5. **Detecta anomalias:** temperatura fora do modelo (inovação acima de 3σ por 3 medidas), vazão baixa com a bomba ligada, aspersão sem efeito no solo, caixa mudando sem explicação (vazamento ou boia), ventilador sem efeito, invariantes do autômato violados e comando sem confirmação.
6. **Decide e atua** (no máximo um comando por atuador a cada 3 medidas):
   - **ventilador:** se prevê 24 °C nos próximos 12 min, liga antes do calor;
   - **aspersão:** se prevê o solo em 30 % na próxima hora, e a caixa tem água, irriga antes de secar;
   - **névoa:** se prevê o VPD em 1,25 kPa nos próximos 12 min, liga antes do ar secar.

   A borda continua desligando cada um no limite de baixo (22 °C, 45 %, 0,95 kPa).
7. **Responde cenários "e se":** roda o modelo sincronizado à frente com outros limites e compara com os atuais:

```bash
curl -s "localhost:3004/e-se?fanOnTemperature=26&dias=2"          # e se o ventilador ligasse a 26 °C?
curl -s "localhost:3004/e-se?irrigationOnSoilMoisture=25&dias=3"   # e se a aspersão esperasse o solo chegar a 25 %?
curl -s localhost:3004/estado                                       # o estado do gêmeo agora
```

O cenário devolve, para os limites atuais e os do cenário: temperatura mínima e máxima, horas acima de 24 °C, solo mínimo, caixa mínima, irrigações, água e energia.

**Onde ver:** o painel do Grafana ganhou a linha **4 · O gêmeo digital** (medida × estimada × prevista 1 h antes, para a temperatura e o solo; erro médio; próxima irrigação; decisões; anomalia), com o histórico gravado pela subscrição *Gemeo digital para o Cygnus*. As páginas 3D e SVG mostram o quadro **Gêmeo digital** no canto de baixo, à direita, com a previsão ± incerteza e os comandos confirmados.

**Resultado no teste** (ESP32 simulada + gêmeo, sem Docker, mesma semente, 4 dias com o primeiro descartado):

| | média de fora 17,3 °C: sombra | 17,3 °C: gêmeo comanda | média de fora 20 °C: sombra | 20 °C: gêmeo comanda |
|---|---|---|---|---|
| horas acima de 24 °C (3 dias) | 13,1 h | 12,8 h | 26,4 h | 25,7 h |
| temperatura máxima | 26,4 °C | 26,1 °C | 28,2 °C | 27,6 °C |
| energia do ventilador | 15,3 kWh | 15,6 kWh | 20,7 kWh | 20,8 kWh |
| erro médio da previsão de 1 h | 0,11 °C | 0,11 °C | 0,15 °C | 0,13 °C |

Com as constantes do curso, o ventilador só tira ~60 % do calor que sobra (a razão 15/39): ao meio-dia a estufa ventilada fica ~5 °C acima de fora e passa de 24 °C em dia quente, com ou sem gêmeo. Antecipar ajuda pouco porque o limite é físico, e o cenário "e se" mostra isso antes de mexer em qualquer limite. O que o gêmeo acrescenta de verdade é a previsão (erro de ~0,1 °C em 1 h), as anomalias e a irrigação planejada.

| Teste de robustez (3 dias; as falhas com o gêmeo só observando) | O que aconteceu |
|---|---|
| bomba entupida (vazão 6 L/min) | acusou "vazão baixa com a bomba ligada" |
| ventilador quebrado (relé liga, nada muda) | acusou "temperatura fora do previsto pelo modelo" e, no calor, o invariante "ar acima de 30 °C" |
| vazamento na caixa | acusou "a caixa muda diferente do previsto" |
| sem falha | nenhuma anomalia |
| cada notificação duplicada (Aula 5) | 719 descartadas; resultado idêntico ao normal |
| 10 % das notificações perdidas (Aula 5) | 18 medidas perdidas tratadas como predição; erro de 1 h foi de 0,09 para 0,28 °C |
| ESP32 ignorando os comandos (Aula 6) | 9 comandos sem confirmação e a anomalia "comando fanOn sem confirmação"; os demais foram "confirmados" porque a própria regra da borda ligou o relé logo depois |

**Limitações do gêmeo:** o modelo tem a mesma estrutura da física simulada (com parâmetros nominais), então o teste é favorável; com a placa real, o viés e o fator de ET passam a carregar o erro de modelo de verdade. O viés de calor também se adapta a uma falha lenta e pode escondê-la depois de algumas medidas. A confirmação olha o estado do relé, que a borda também muda: ela prova que o relé está como o gêmeo pediu, não que foi o comando que o mudou. A decisão é por regras sobre a previsão, não um controle preditivo otimizado (MPC, Aula 10). A umidade do ar segue a mesma regra empírica da simulação.

## Como subir (Codespace ou máquina com Docker)

**Jeito mais fácil**, da raiz do repositório:

```bash
git pull && bash estufa/subir.sh
```

Ou, só com o Compose: `python3 estufa/seguranca/criar_env.py` (na 1ª vez) e `docker compose up -d`, da raiz. O `docker-compose.yml` da raiz inclui os dois de `fiware/`, e o serviço `configurar` faz o cadastro antes da ESP32.

O script faz os passos abaixo na ordem, para no primeiro erro e, no fim, mostra os contêineres, a última medida e o link do painel. Pode rodar sempre: com a pilha no ar, parada, ou depois que o Codespace desligou. Também serve para atualizar quem tinha a versão anterior.

**Num Windows só com o Docker Desktop** (sem Git, bash nem Python, como num PC de laboratório):
1. Abra o Docker Desktop e espere ele ficar pronto.
2. Baixe o projeto em https://github.com/Kyourashi/Projeto-PEL220 → botão verde **Code** → **Download ZIP**, e extraia.
3. Dê dois cliques em `estufa\subir.bat`.

O `subir.bat` chama o `estufa/subir.ps1`, que faz o mesmo que o `subir.sh`. Se o PC não tiver Python, o `configurar.py` roda num contêiner `python:3.12.16-alpine`, que fala com a Base pela rede do Docker (o Orion e o IoT Agent só atendem o `127.0.0.1` do computador). No fim, a estufa em 3D abre no navegador. Na primeira vez, o Docker baixa as imagens, o que leva alguns minutos.

**Passo a passo** (o que o script faz):

```bash
git pull
cd fiware
docker compose stop esp32-estufa gravador-clima   # só voltam depois do cadastro
docker compose up -d --wait orion
docker compose up -d --wait iot-agent
docker compose up -d --wait cygnus            # inclui o MySQL
python3 ../estufa/configurar.py               # estufa, provisionamento e subscrições (pode repetir)
docker compose up -d --build esp32-estufa     # só DEPOIS do configurar.py
docker compose up -d --build gravador-clima   # sobe junto o clima-externo da Base
docker compose up -d grafana-estufa           # o painel, na porta 3002
docker compose restart grafana-estufa         # carrega o painel do arquivo
```

**Para atualizar quem já tinha a versão anterior** (LDR, limites 24/28 °C): `git pull && bash estufa/subir.sh`. O script para a ESP32 antes do cadastro, porque o `configurar.py` percebe que o `dispositivo.json` mudou e reprovisiona a placa. O histórico fica.

- **No Codespace:** aba **Portas** → porta **3002** → ícone do globo. O painel abre direto, sem login. Para editar, entre com `admin` e a `GRAFANA_SENHA_ADMIN` do `fiware/.env`. Se a 3002 não estiver na lista (o link dá *HTTP ERROR 404*), clique em **Encaminhar uma Porta**, digite `3002` e aperte Enter.
- **O Codespace para sozinho após 30 min sem uso**, e a pilha para junto. Para a apresentação, aumente o tempo em GitHub → *Settings* → *Codespaces* → *Default idle timeout* (até 240 min). A mudança vale na próxima vez que o Codespace iniciar.
- **Depois que o Codespace para, rode de novo `bash estufa/subir.sh`.** O desligamento é brusco. Sem correção, o Orion não voltaria (`container fiware-orion exited (1)`, com `PID-file ... found` no log), porque sobra um arquivo de PID de antes. O `docker-compose.override.yml` põe o `/tmp` do Orion em memória, e o arquivo some a cada partida.
- **Para apresentar, suba a pilha uns 30 min antes:** o painel mostra os últimos 30 min, e o DLI só se estabiliza depois do primeiro "dia" simulado completo (20 min). Antes disso, ele projeta o que já passou e pode aparecer laranja.
- **Espere alguns minutos:** as curvas começam vazias e o histórico cresce uma medida a cada 5 s. A simulação tem **um relógio só**, acelerado 72x:
  - um dia de 24 h dura 20 min (10 de sol e 10 de noite), e cada medida vale **6 min simulados**; calor, solo, água da caixa, boia e névoa andam todos nesse relógio. Os 6 min vêm da Aula 2: com τ = 15 min (estufa ventilada), a subida leva ~33 min e cabem 5,5 amostras nela, dentro da regra de 4 a 10;
  - a temperatura de fora é a **real** (do `clima-externo`) como média do dia, mais o ciclo do dia simulado (± 6 °C, como na estufa do curso); a estufa segue o balanço de energia da Aula 2 (`C·dT/dt = K·(T_fora − T) + S`, τ = 39 min fechada e 15 min ventilada) e troca calor com ela, então dentro fica sempre um pouco acima de fora e o ventilador não esfria abaixo de fora;
  - o solo segue um balanço de água em litros: cada irrigação leva ~430 L da caixa (ela cai para ~140 L e a boia enche de novo), sobe o solo de 30 para ~48 % e acontece a cada ~2,4 dias simulados (~48 min);
  - o ventilador liga perto do meio-dia e fica desligado à noite.
- **O clima entra a cada 15 min.** Sem internet, o `clima-externo` responde valores simulados, com `source = simulado`.
- **Para conferir as subscrições:** `curl -s -H 'fiware-service: estufa' -H 'fiware-servicepath: /' localhost:1026/v2/subscriptions`. O esperado é `status: active`, `timesSent` subindo e `lastSuccessCode: 200`.
- **A tabela `estufa_error_log`** pode ter uma linha "doesn't exist" de cada tabela nova. É normal: o Cygnus tenta gravar, cria a tabela e grava de novo, sem perder a leitura.
- **Para mandar um comando à mão:**

  ```bash
  curl -s -X PATCH 'localhost:1026/v2/entities/urn:ngsi-ld:Device:ESP32-001/attrs?type=Device' \
    -H 'fiware-service: estufa' -H 'fiware-servicepath: /' -H 'Content-Type: application/json' \
    -d '{"pumpOn": {"type": "command", "value": ""}}'
  ```

- **Para parar sem perder o histórico:** `docker compose stop`. Nunca use `down -v`.

## As três perguntas

| # | Pergunta | Para quem | Que decisão apoia | Visualização |
|---|---|---|---|---|
| 1 | **A estufa está bem agora?** | o operador da estufa | intervir já (ex.: 25 °C com o ventilador desligado, solo abaixo de 30 % sem a aspersão, VPD acima de 1,5 kPa, caixa abaixo de 20 %) | **Gauge** nas faixas (temperatura, solo, VPD, DLI e caixa d'água) + **Stat** dos quatro relés + **Stat** com a curva do período (umidade do ar, luz dentro, luz no teto e vazão) + **Stat** da idade do dado |
| 2 | **O controle mantém a estufa nas faixas?** | o grupo, que projeta e ajusta a regra (e, na Aula 9, o gêmeo digital) | manter ou mudar os limites 22/24 °C, 30/45 %, 15/20 klx e 0,95/1,25 kPa; ver se a histerese oscila rápido demais; separar "regra ruim" de "dia quente" com a temperatura de fora | **Time series** com as linhas dos limites (temperatura, solo, luz e VPD) e a temperatura externa + **State timeline** dos quatro relés |
| 3 | **Quanto tempo os atuadores ficam ligados?** | quem paga a energia (os quatro relés) e a água (aspersão e névoa) | prever o consumo; avaliar se mudar um limite compensa | **Bar chart** do tempo ligado por janela de 5 min + **Bar gauge** do período (%) + **Stat** (acionamentos, Wh e litros) + **Time series** da caixa e da vazão |

Seguimos a regra da Aula 7: a pergunta escolhe a visualização.
- O valor de **agora** vai num Gauge, quando há uma faixa a respeitar, ou num Stat.
- A **evolução**, num Time series.
- O **estado** de cada relé, num State timeline.
- O **resumo por período**, num Bar chart.

As cores da Pergunta 1:

| Painel | Azul | Verde | Laranja | Vermelho |
|---|---|---|---|---|
| Temperatura | abaixo de 18 °C | 18 a 24 °C | — | a partir de 24 °C (o ventilador deve estar ligado) |
| Umidade do solo | a partir de 45 % (a aspersão deve desligar) | 30 a 45 % | — | abaixo de 30 % (a aspersão deve ligar) |
| VPD | abaixo de 0,45 kPa (ar úmido demais) | 0,45 a 1,25 kPa | 1,25 a 1,5 kPa (a névoa deve estar ligada) | acima de 1,5 kPa (estresse) |
| DLI (24 h) | — | 14 a 18 mol/m²/dia | fora da faixa | — |
| Caixa d'água (500 L) | — | a partir de 40 % (200 L) | 20 a 40 % | abaixo de 20 % (100 L): a bomba fica bloqueada |
| Idade do dado: nó ESP32 (publica a cada 5 s) | — | abaixo de 15 s | 15 a 60 s (3 a 12 rodadas perdidas) | a partir de 60 s: nó mudo |
| Idade do dado: clima externo (a cada 15 min) | — | abaixo de 20 min | 20 a 30 min | a partir de 30 min: duas leituras perdidas |

**Por que a idade.** Os Gauges e Stats mostram a última linha gravada. Se o nó para de publicar, o último valor fica parado na tela com cara de saudável; só a idade acusa. Teste feito com `docker stop esp32-estufa`: a idade do nó ficou vermelha em 72 s, enquanto os medidores continuavam verdes.

Umidade do ar, luz e vazão ficam sem faixa, só com a curva do período. Quem julga o ar é o VPD, e quem julga a luz é o DLI. Vazão zero é normal com a bomba desligada; o problema é a bomba ligada com vazão baixa (consulta no Orion mais abaixo).

As cores das curvas são fixas em todo o painel: laranja para a temperatura, roxo para o que vem de fora (o clima e a luz no teto), azul-claro para a umidade e a água, amarelo para a luz dentro. Os relés: verde para o ventilador, azul para a aspersão, amarelo-ouro para as lâmpadas e verde-água para a névoa.

### A consulta de cada painel

Todas leem as tabelas do Cygnus. Nelas, `attrValue` é **texto** e `recvTimeTs` está em **milissegundos**, por isso as consultas usam `CAST` e `/ 1000`. As consultas ficam em `grafana/gerar_painel.py`, que gera o JSON do painel. Os limites, as potências e a capacidade da caixa saem do `modelo-dados/`; se eles mudarem, rode o gerador de novo.

**Pergunta 1 — Gauge** (temperatura; o mesmo para `soilMoisture`, `vaporPressureDeficit` e `tankWaterVolume`)

```sql
SELECT
  recvTimeTs / 1000 AS "time",
  CAST(attrValue AS DECIMAL(10,2)) AS "temperatura"
FROM `urn_ngsi-ld_Device_ESP32-001_Device`
WHERE attrName = 'temperature'
ORDER BY recvTimeTs DESC
LIMIT 1
```

**Pergunta 1 — Stat com curva** (umidade do ar, luz dentro, luz no teto e vazão): a mesma consulta da Pergunta 2, com `relativeHumidity`, `illuminance`, `outdoorIlluminance` ou `waterFlow`; o Stat mostra o último valor e a curva ao fundo. A umidade usa `CAST(attrValue AS DECIMAL(6,2))`, porque vai de 0 a 1. A luz usa `CAST(attrValue AS DECIMAL(10,1)) / 1000`, para mostrar em klx.

**Pergunta 1 — Gauge do DLI** (formato *Table*; o painel tem janela própria de 24 h, independente do seletor)

```sql
SELECT
  AVG(CAST(attrValue AS DECIMAL(10,1))) * 0.0185 * 86400 / 1000000 AS "DLI"
FROM `urn_ngsi-ld_Device_ESP32-001_Device`
WHERE attrName = 'illuminance'
  AND $__unixEpochFilter(recvTimeTs / 1000)
```

**Pergunta 1 — Relés agora** (formato *Table*, sem CAST; uma subconsulta por relé; mapeamento `ON` → Ligado, `OFF` → Desligado)

```sql
SELECT
  (SELECT attrValue FROM `urn_ngsi-ld_Device_ESP32-001_Device` WHERE attrName = 'fanState'  ORDER BY recvTimeTs DESC LIMIT 1) AS "ventilador",
  (SELECT attrValue FROM `urn_ngsi-ld_Device_ESP32-001_Device` WHERE attrName = 'pumpState' ORDER BY recvTimeTs DESC LIMIT 1) AS "bomba",
  (SELECT attrValue FROM `urn_ngsi-ld_Device_ESP32-001_Device` WHERE attrName = 'lampState' ORDER BY recvTimeTs DESC LIMIT 1) AS "lâmpadas",
  (SELECT attrValue FROM `urn_ngsi-ld_Device_ESP32-001_Device` WHERE attrName = 'mistState' ORDER BY recvTimeTs DESC LIMIT 1) AS "nebulização"
```

**Pergunta 1 — Idade do dado** (formato *Table*; segundos desde a última linha de cada tabela; `recvTimeTs` é texto, por isso o `CAST` antes do `MAX`)

```sql
SELECT
  (UNIX_TIMESTAMP(NOW(3)) * 1000 - (SELECT MAX(CAST(recvTimeTs AS UNSIGNED)) FROM `urn_ngsi-ld_Device_ESP32-001_Device`)) / 1000 AS "nó ESP32",
  (UNIX_TIMESTAMP(NOW(3)) * 1000 - (SELECT MAX(CAST(recvTimeTs AS UNSIGNED)) FROM `urn_ngsi-ld_WeatherObserved_FEI_WeatherObserved`)) / 1000 AS "clima externo"
```

**Pergunta 2 — Time series, dentro** (`temperature`; o mesmo para `soilMoisture`, `vaporPressureDeficit`, `illuminance` e `outdoorIlluminance`)

```sql
SELECT
  recvTimeTs / 1000 AS "time",
  CAST(attrValue AS DECIMAL(6,1)) AS "dentro"
FROM `urn_ngsi-ld_Device_ESP32-001_Device`
WHERE attrName = 'temperature'
  AND $__unixEpochFilter(recvTimeTs / 1000)
ORDER BY recvTimeTs ASC
```

**Pergunta 2 — Time series, lá fora** (consulta B do mesmo gráfico, em degraus)

Há uma leitura a cada 15 min, e uma janela de 30 min tem só duas ou três. A consulta junta três coisas: a última leitura antes da janela, as leituras da janela e a última leitura repetida no fim. Assim a linha cobre o gráfico inteiro, e cada leitura vale até a próxima.

```sql
SELECT t_s AS "time", externa AS "lá fora"
FROM (
  (SELECT recvTimeTs / 1000 AS t_s, CAST(attrValue AS DECIMAL(6,1)) AS externa
   FROM `urn_ngsi-ld_WeatherObserved_FEI_WeatherObserved`
   WHERE attrName = 'temperature' AND recvTimeTs < $__unixEpochFrom() * 1000
   ORDER BY recvTimeTs DESC LIMIT 1)
  UNION ALL
  (SELECT recvTimeTs / 1000, CAST(attrValue AS DECIMAL(6,1))
   FROM `urn_ngsi-ld_WeatherObserved_FEI_WeatherObserved`
   WHERE attrName = 'temperature' AND $__unixEpochFilter(recvTimeTs / 1000))
  UNION ALL
  (SELECT $__unixEpochTo(), CAST(attrValue AS DECIMAL(6,1))
   FROM `urn_ngsi-ld_WeatherObserved_FEI_WeatherObserved`
   WHERE attrName = 'temperature' AND recvTimeTs <= $__unixEpochTo() * 1000
   ORDER BY recvTimeTs DESC LIMIT 1)
) AS leituras
ORDER BY t_s
```

**Pergunta 2 — State timeline** (uma consulta por relé: `fanState`, `pumpState`, `lampState` e `mistState`)

```sql
SELECT
  recvTimeTs / 1000 AS "time",
  attrValue AS "ventilador"
FROM `urn_ngsi-ld_Device_ESP32-001_Device`
WHERE attrName = 'fanState'
  AND $__unixEpochFilter(recvTimeTs / 1000)
ORDER BY recvTimeTs ASC
```

**Pergunta 3 — Bar chart** (tempo ligado por janela de 5 min)

```sql
SELECT
  $__unixEpochGroupAlias(recvTimeTs / 1000, '5m'),
  100 * AVG(CASE WHEN attrName = 'fanState'  THEN attrValue = 'ON' END) AS "ventilador",
  100 * AVG(CASE WHEN attrName = 'pumpState' THEN attrValue = 'ON' END) AS "bomba",
  100 * AVG(CASE WHEN attrName = 'lampState' THEN attrValue = 'ON' END) AS "lâmpadas",
  100 * AVG(CASE WHEN attrName = 'mistState' THEN attrValue = 'ON' END) AS "nebulização"
FROM `urn_ngsi-ld_Device_ESP32-001_Device`
WHERE attrName IN ('fanState', 'pumpState', 'lampState', 'mistState')
  AND $__unixEpochFilter(recvTimeTs / 1000)
GROUP BY 1
ORDER BY 1
```

**Pergunta 3 — Bar gauge do período** (formato *Table*): a mesma média, sem o `GROUP BY`.

**Pergunta 3 — Acionamentos** (formato *Table*: quantas vezes cada relé passou de OFF para ON)

```sql
SELECT
  SUM(attrName = 'fanState')  AS "ventilador",
  SUM(attrName = 'pumpState') AS "bomba",
  SUM(attrName = 'lampState') AS "lâmpadas",
  SUM(attrName = 'mistState') AS "nebulização"
FROM (
  SELECT attrName, attrValue,
         LAG(attrValue) OVER (PARTITION BY attrName ORDER BY recvTimeTs) AS anterior
  FROM `urn_ngsi-ld_Device_ESP32-001_Device`
  WHERE attrName IN ('fanState', 'pumpState', 'lampState', 'mistState')
    AND $__unixEpochFilter(recvTimeTs / 1000)
) AS mudancas
WHERE attrValue = 'ON' AND anterior = 'OFF'
```

**Pergunta 3 — Energia e água** (formato *Table*; potências nominais do `dispositivo.json`; água da aspersão pela vazão medida, a da névoa pela nominal)

```sql
SELECT
  541  * 5 * SUM(attrName = 'fanState'  AND attrValue = 'ON') / 3600 AS "ventilador",
  750  * 5 * SUM(attrName = 'pumpState' AND attrValue = 'ON') / 3600 AS "bomba",
  2000 * 5 * SUM(attrName = 'lampState' AND attrValue = 'ON') / 3600 AS "lâmpadas",
  48   * 5 * SUM(attrName = 'mistState' AND attrValue = 'ON') / 3600 AS "nebulização",
  5 * SUM(CASE WHEN attrName = 'waterFlow' THEN CAST(attrValue AS DECIMAL(6,1)) ELSE 0 END) / 60 AS "água da aspersão",
  60 * 5 * SUM(attrName = 'mistState' AND attrValue = 'ON') / 3600 AS "água da névoa"
FROM `urn_ngsi-ld_Device_ESP32-001_Device`
WHERE attrName IN ('fanState', 'pumpState', 'lampState', 'mistState', 'waterFlow')
  AND $__unixEpochFilter(recvTimeTs / 1000)
```

**Pergunta 3 — Caixa e vazão** (Time series): a mesma consulta da Pergunta 2, com `tankWaterVolume` (eixo da esquerda, em L) e `waterFlow` (eixo da direita, em L/min).

### As contas por trás dos painéis

**Tempo ligado.** A média das amostras dá a fração do tempo ligado:

$$
D = \frac{t_{ON}}{t_{total}} \approx \frac{1}{N} \sum_{i=1}^{N} s_i
$$

- **D:** ciclo de trabalho, a fração do tempo com o relé ligado (no painel, × 100 = %).
- **t_ON, t_total:** tempo ligado e tempo total do período, em segundos.
- **s_i:** vale 1 se a amostra *i* está `ON` e 0 se está `OFF`. Vem dos estados dos relés (`fanState`, `pumpState`, `lampState`, `mistState`) gravados pelo Cygnus.
- **N:** número de amostras no período, uma a cada 5 s (o intervalo da ESP32).

A aproximação vale porque as amostras são igualmente espaçadas: cada uma "representa" o mesmo Δt.

> **Δt na simulação:** com a placa real, cada amostra vale Δt = 5 s. Na ESP32 simulada, um dia dura 20 min (compressão 72), então cada amostra vale **Δt = 360 s simulados** (6 min): é o valor que o painel usa (`DT_SIM` em `grafana/gerar_painel.py`). Os exemplos abaixo usam a placa real (5 s); para a simulação, troque 5 por 360.

**Energia.** Como cada amostra `ON` vale Δt de relé ligado:

$$
E = \frac{P \cdot \Delta t \cdot \sum s_i}{3600}
$$

- **E:** energia no período (Wh).
- **P:** potência nominal (W). Vem dos atributos estáticos da ESP32: `fanRatedPower` = 541 W, `pumpRatedPower` = 750 W, `lampRatedPower` = 2.000 W e `mistRatedPower` = 48 W.
- **Δt = 5 s:** intervalo entre amostras.
- **Σ s_i:** número de amostras `ON` do relé no período.
- **3600:** converte segundos em horas.

**Água.** Cada amostra de vazão vale Δt de água passando no cano:

$$
V = \frac{\Delta t \cdot \sum q_i}{60}
$$

- **V:** água no período (L).
- **q_i:** vazão medida na amostra *i* (L/min). Vem do `waterFlow`; é zero com a bomba desligada.
- **Δt = 5 s:** intervalo entre amostras.
- **60:** converte segundos em minutos.

Exemplo para 30 min (360 amostras), com o ventilador ligado em 72 e a bomba em 36, a 18 L/min:
- ventilador: E = 541 × 5 × 72 / 3600 = **54,1 Wh**;
- bomba: E = 750 × 5 × 36 / 3600 = **37,5 Wh**, e V = 5 × (36 × 18) / 60 = **54 L**;
- lâmpadas ligadas em 40: E = 2000 × 5 × 40 / 3600 = **111,1 Wh**, mais que o ventilador e a bomba juntos.

Pela vazão de catálogo (`pumpFlowRate` = 3.000 L/h = 50 L/min), a conta daria 150 L: quase o triplo. A vazão de catálogo é a máxima, sem pressão na saída da bomba; na aspersão, o regulador de pressão segura os aspersores em 2,3 bar e a vazão fica nos 18 L/min de projeto ([a conta](#a-bomba-chega-à-pressão-dos-aspersores)). Os 18 L/min da simulação (12 aspersores × 90 L/h) são premissa; o medidor mostra o valor real.

**Litros na caixa** (ultrassom na tampa). O sensor mede a distância até a água, e a ESP32 converte em litros:

$$
a = 1000 \cdot A \cdot (H - d), \qquad A = \frac{\pi D^2}{4}
$$

- **a:** água na caixa (L), o `tankWaterVolume`.
- **A:** área da base da caixa (m²).
- **D:** diâmetro interno (m). Premissa: caixa cilíndrica de D = 0,92 m, então A = 0,665 m².
- **H:** distância do sensor ao fundo (m). Premissa: H = 1,00 m, sensor na tampa.
- **d:** distância medida do sensor até a água (m).
- **1000:** converte m³ em L.

Exemplo: d = 0,52 m dá a = 1000 × 0,665 × (1,00 − 0,52) = **319 L** (64 % da caixa).

Cheia (500 L), a água fica a 500 / (1000 × 0,665) = 0,75 m do fundo, e o sensor a d = 0,25 m dela: fora da zona cega de 20 cm do JSN-SR04T. Numa caixa cônica (as comuns, de polietileno), troque a conta por uma tabela d → litros, medida enchendo a caixa de 50 em 50 L.

**Vazão** (medidor de pulsos, efeito Hall). Uma turbina gira com a água e gera pulsos, que a ESP32 conta a cada leitura:

$$
q = \frac{60 \cdot n}{K \cdot \Delta t}
$$

- **q:** vazão (L/min), o `waterFlow`.
- **n:** pulsos contados no intervalo.
- **K:** pulsos por litro. No YF-S201, 450 pulsos/L (folha de dados; o mesmo que f = 7,5 × Q).
- **Δt = 5 s:** intervalo da leitura.
- **60:** converte segundos em minutos.

Exemplo: n = 675 pulsos em 5 s dá q = 60 × 675 / (450 × 5) = **18 L/min**.

A precisão de catálogo é ±10 %. Para melhorar, calibre com um balde: passe um volume conhecido, conte os pulsos e use o K encontrado.

**Água da névoa.** O medidor fica no cano da aspersão, então a névoa entra pela vazão nominal, como a energia:

$$
V_n = \frac{Q_n \cdot \Delta t \cdot \sum s_i}{3600}
$$

- **V_n:** água da névoa no período (L).
- **Q_n:** vazão nominal dos bicos (L/h). Vem de `mistFlowRate` = 60 L/h (10 bicos × 6 L/h).
- **Δt = 5 s:** intervalo entre amostras.
- **Σ s_i:** número de amostras com `mistState = ON` no período.
- **3600:** converte segundos em horas.

Exemplo: 30 min com a névoa ligada em 24 amostras dá V_n = 60 × 5 × 24 / 3600 = **2 L**. A caixa vê as duas águas; o medidor, só a da aspersão.

**Luz dentro e as lâmpadas.** O BH1750 de dentro vê o sol que passa pelo filme e a luz das lâmpadas:

$$
l = \tau \cdot e + E_L \cdot s_L
$$

- **l:** luz dentro, na altura das plantas (lx), o `illuminance`. É a que entra no DLI.
- **e:** luz no teto, lá fora (lx), o `outdoorIlluminance`.
- **τ:** fração da luz de fora que chega às plantas. Premissa: 0,68.
- **E_L:** luz das lâmpadas no sensor (lx). Premissa: 5.400 lx.
- **s_L:** 1 com as lâmpadas ligadas, 0 com elas desligadas (`lampState`).

Exemplo: no começo do dia, e = 9.000 lx com as lâmpadas ligadas dá l = 0,68 × 9.000 + 5.400 = **11.520 lx**.

**Por que dois BH1750.** A regra das lâmpadas usa o do teto. Se usasse o de dentro, a luz das próprias lâmpadas (5.400 lx) entraria na medida, e ela é maior que a folga entre ligar e desligar (5.000 lx). Perto do limite, as lâmpadas acenderiam, a leitura passaria do limite de desligar, elas apagariam, e o ciclo se repetiria. O sensor do teto não vê as lâmpadas.

**Potência das lâmpadas** (premissa de projeto):

$$
P_L = \frac{PPFD \cdot A}{PPE}
$$

- **P_L:** potência elétrica das lâmpadas (W), o `lampRatedPower`.
- **PPFD:** fluxo de fótons de complemento nas plantas (µmol/m²/s). Premissa: 100 µmol/m²/s.
- **A:** área da estufa (m²). 50 m², o `area` da AgriGreenhouse.
- **PPE:** eficácia das luminárias (µmol/J). Premissa: 2,5 µmol/J, acima do mínimo de 1,9 µmol/J da DLC.

Exemplo: P_L = 100 × 50 / 2,5 = **2.000 W**. Pelo fator da luz do sol, 100 µmol/m²/s equivalem a 100 ÷ 0,0185 ≈ **5.400 lx**, o E_L da simulação.

Na simulação, esses números são o consumo do tempo **simulado** do período (cada amostra vale 6 min; 30 min de painel são ~1,5 dia simulado), coerente com a água que sai da caixa e com o solo. Com a placa real, cada amostra vale 5 s e eles passam a ser o consumo de verdade.

**VPD.** Calculado na ESP32, com a temperatura e a umidade já arredondadas:

$$
VPD = e_s(T)\,(1-UR), \qquad e_s(T)=0{,}6108\,e^{\frac{17{,}27\,T}{T+237{,}3}}
$$

- **VPD:** déficit de pressão de vapor (kPa).
- **e_s(T):** pressão de vapor de saturação na temperatura T (kPa). É a equação de Tetens, a mesma da FAO-56.
- **T:** temperatura do ar (°C, DHT22).
- **UR:** umidade relativa de 0 a 1 (DHT22).

Exemplo: com T = 23,4 °C e UR = 0,72, e_s = 2,878 kPa e **VPD = 2,878 × 0,28 = 0,81 kPa** (verde).

**DLI.** A média de um dia inteiro vezes os segundos do dia dá a soma do dia:

$$
DLI = \frac{0{,}0185 \cdot \bar{E}_v \cdot 86\,400}{10^6}
$$

- **DLI:** luz diária integrada (mol/m²/dia).
- **Ē_v:** média da iluminância nas últimas 24 h (lx, BH1750 de dentro: sol e lâmpadas).
- **0,0185:** converte lux em PPFD (µmol/m²/s), para luz do sol (tabela Apogee/Hydrofarm).
- **86 400:** segundos em um dia.
- **10⁶:** converte µmol em mol.

Exemplo: Ē_v = 10.000 lx dá DLI = 0,0185 × 10.000 × 86.400 / 10⁶ = **16,0 mol/m²/dia** (verde).

A conta é a definição do DLI quando as 24 h estão no histórico. Com menos tempo de dados, é uma projeção pelo que já foi medido. Na simulação, um "dia" dura 20 min, e a média de vários dias simulados é a mesma de um dia real com o mesmo perfil de luz.

## As decisões da cultura e de onde vem cada número

| O quê | Valor | De onde vem |
|---|---|---|
| Cultura | alface | decisão do grupo: ciclo curto e pede menos luz que o tomate |
| Faixa de temperatura da alface | 18 a 23 °C, com umidade relativa de 60 a 75 % | [Cultivando o Saber (FAG)](https://cultivandosaber.fag.edu.br/index.php/cultivando/article/download/632/554) |
| Ventilador | liga em 24 °C e desliga em 22 °C | premissa do grupo: logo acima do topo da faixa, com 2 °C de histerese |
| Faixa do VPD | 0,45 a 1,25 kPa; estresse acima de 1,5 kPa | [Groen Kennisnet](https://wiki-groenkennisnet.atlassian.net/wiki/x/XgC3) e [Vegetable Research (2023)](https://maxapress.com/data/article/vegres/preview/pdf/VR-2023-0020.pdf) |
| DLI da alface | 14 a 18 mol/m²/dia | [Michigan State University](https://www.canr.msu.edu/floriculture/uploads/files/investment-considerations.pdf) |
| Lux → PPFD (luz do sol) | 0,0185 µmol/m²/s por lx | [Apogee/Hydrofarm](https://s3.amazonaws.com/hydrofarmpubdocs/greenbeamsppfconversiontables.pdf) |
| BH1750 | 1 a 65.535 lx, ±20 % | [folha de dados AZ-Delivery](https://cdn.shopify.com/s/files/1/1509/1638/files/GY-302_Licht_Sensor_Modul_Datenblatt_AZ-Delivery_Vertriebs_GmbH.pdf) |
| Ventilação necessária | 1 renovação do ar por minuto; para 50 m² × 3 m de pé-direito (premissa), 150 m³/min | [Hortidaily](https://www.hortidaily.com/article/9857497/a-guide-to-greenhouse-ventilation-sizing/) |
| Ventilador: `fanRatedPower` | **541 W** = 6.604 cfm ÷ 12,2 cfm/W (J&D VNS30S850, 30", ½ HP). Entrega 187 m³/min, ou 1,25 renovação/min | [catálogo J&D](https://www.greenhousemegastore.com/j-d-typhoon-exhaust-fan-fa--vns) |
| Bomba: `pumpRatedPower` | **750 W** (Ferrari IDB-50 Premium, 1 cv, até 60 mca). A IDB-35 (¼ cv) não chega à pressão dos aspersores ([a conta](#a-bomba-chega-à-pressão-dos-aspersores)) | [catálogo do revendedor](https://www.lojadomecanico.com.br/produto/595900/33/619/bomba-dagua-periferica-idb-50-premium-1-cv-bivolt-ferrari-aab1010028) |
| Bomba: `pumpFlowRate` | **3.000 L/h**, a vazão máxima do catálogo, sem pressão na saída. Na aspersão, a vazão é a do ponto de operação (a real vem do medidor, `waterFlow`) | o mesmo catálogo |
| Bomba: vazão na aspersão | **18 L/min** = 12 aspersores × 90 L/h | premissa da simulação (`VAZAO_LPM`) |
| Aspersores | invertidos, pendurados no alto: 4 por canteiro, a 1,7 m. O Netafim SpinNet tem vazões de 50 a 200 L/h (nominal a 2,3 bar) e trabalha de 2,0 a 3,0 bar | [Netafim SpinNet](https://www.ghlinc.com/documents/T_Irrigation/Irrigation_Netafim_aspersion_SpinNet_FT_EN.pdf) |
| Pressão da bomba | a aspersão pede **≈ 25,5 mca** a 18 L/min; a IDB-50 Premium dá ≈ 38 mca, e um **regulador de pressão de ≈ 2,5 bar** na saída da bomba deixa 2,3 bar no aspersor | [a conta](#a-bomba-chega-à-pressão-dos-aspersores) |
| Caixa d'água: `tankCapacity` | **500 L**, cilíndrica, D = 0,92 m; reserva: laranja abaixo de 40 % | premissa do grupo |
| Caixa: mínimo da bomba (`irrigationMinTankVolume`) | **100 L** (20 %): abaixo disso, a ESP32 bloqueia a bomba, também no comando manual (`pumpOn` responde `ERRO - caixa abaixo do mínimo, bomba bloqueada`). Só libera com **150 L**, para não ficar liga-desliga perto do mínimo | premissa do grupo (`CAIXA_MINIMA`, `CAIXA_RETOMA`) |
| Reposição pela boia | **3 L/min**, da rede | premissa da simulação (`BOIA_LPM`) |
| Nível da caixa | ultrassom à prova d'água JSN-SR04T: 20 a 600 cm, zona cega de 20 cm | [folha de dados JSN-SR04T-2.0](https://www.mikrocontroller.net/attachment/541933/JSN-SR04T-2.0.pdf) |
| Vazão | YF-S201 (efeito Hall): 1 a 30 L/min, 450 pulsos/L, ±10 % | [Components101](https://components101.com/sensors/yf-s201-water-flow-measurement-sensor) |
| Irrigação | **aspersão por cima**, escolha do grupo: molha a estufa toda | se a cultura for alface, a [Embrapa](https://www.infoteca.cnptia.embrapa.br/infoteca/bitstream/doc/1042266/1/cot179.pdf) recomenda evitar folhas molhadas por muito tempo e preferir o gotejamento |
| Nebulização: bicos | **10 bicos × 6 L/h = 60 L/h** (`mistFlowRate`), de 3,1 a 4,1 bar | [guia de nebulizadores da Hunter](https://agriculture.hunterirrigation.com/sites/senninger.hunterindustries.com/files/fogger-installation-guide.pdf): 6,05 L/h por bico; o número de bicos é premissa |
| Nebulização: bomba | **48 W** (`mistRatedPower`) = 12 V × 4 A, bomba de diafragma de 70 psi (4,8 bar) e 2,7 L/min. A IDB-50 da aspersão teria pressão, mas gastaria 750 W para dar 1 L/min | [anúncio da Seaflo 21S](https://www.casasbahia.com.br/bomba-de-pressurizacao-12v-seaflo-07-gpm-21s-70psi/p/1572832984) |
| Nebulização: quando | liga com VPD ≥ 1,25 kPa (o fim da faixa verde) e desliga com VPD ≤ 0,95 kPa | premissa do grupo; a névoa costuma ser comandada pelo VPD ([Greenhouse Management](https://www.greenhousemag.com/article/cooling-your-greenhouse-with-fog)) |
| Lâmpadas: `lampRatedPower` | **2.000 W** = 100 µmol/m²/s × 50 m² ÷ 2,5 µmol/J | premissa; mínimo da DLC: 1,9 µmol/J ([Universidade de Kentucky](https://greenhousehort.ca.uky.edu/sites/greenhousehort.ca.uky.edu/files/2022-03/LED%20Efficacy.pdf)) |
| Lâmpadas: quando | ligam com menos de 15 klx no teto e desligam acima de 20 klx; à noite (abaixo de 500 lx), desligadas: só completam o dia | premissa do grupo |
| Dois BH1750 na mesma ESP32 | endereços I2C 0x23 e 0x5C, escolhidos pelo pino ADDR | [Wolles Elektronikkiste](https://wolles-elektronikkiste.de/en/bh1750fvi-gy-30-302-ambient-light-sensor) |
| Luz lá fora e dentro | 50.000 lx no teto ao meio-dia; 68 % chegam às plantas | premissas da simulação (`PICO_LUX`, `TRANSMISSAO`) |
| Clima a cada 15 min | o "current" da Open-Meteo vem da previsão de 15 em 15 min | [Open-Meteo](https://open-meteo.com/) |

**A água já é medida; a energia ainda é nominal.** O próximo passo é o sensor de energia (PZEM-004T na rede AC, ou INA219 em 12 V), e então a energia também vira atributo de origem **medida**.

**Escala:** os valores são da estufa de 50 m² do modelo. Para uma maquete, troque os números nominais em `modelo-dados/provisionamento/dispositivo.json` (potências, vazões e capacidade da caixa) e as premissas da simulação no `fiware/docker-compose.override.yml` (`CAIXA_LITROS`, `CAIXA_MINIMA`, `CAIXA_RETOMA`, `VAZAO_LPM`, `BOIA_LPM`, `NEBLINA_LPM`, `LAMPADA_LUX`), com o `irrigationMinTankVolume` em `modelo-dados/exemplos/AgriGreenhouse.json`. Depois, rode o `configurar.py` e o `gerar_painel.py`.

### A bomba chega à pressão dos aspersores?

A bomba precisa vencer a pressão do aspersor, a altura até o bico e as perdas no cano:

$$
H = \frac{p}{\rho \, g} + \Delta z + h_f \, (1 + k)
$$

- **H:** altura manométrica que a bomba precisa dar (mca), com a vazão de projeto Q = 18 L/min = 1,08 m³/h (12 aspersores × 90 L/h, premissa).
- **p = 230 kPa (2,3 bar):** pressão em que o SpinNet dá a vazão nominal ([folha de dados Netafim](https://www.ghlinc.com/documents/T_Irrigation/Irrigation_Netafim_aspersion_SpinNet_FT_EN.pdf)); p/(ρ·g) = 23,5 m.
- **ρ = 998 kg/m³, g = 9,81 m/s²:** água a 20 °C.
- **Δz = 1,7 m:** do fundo da caixa, no chão, até o bico, a 1,68 m (traçado da estufa 3D; conservador).
- **h_f = 0,27 m:** perda distribuída (Hazen-Williams), PVC 25 mm (diâmetro interno de 21,6 mm), C = 140, no caminho de ≈ 16 m até o último aspersor, com a vazão caindo a cada ramal (premissas).
- **k = 0,3:** perdas localizadas (curvas e tês), 30 % das distribuídas (premissa).

H = 23,5 + 1,7 + 0,27 × 1,3 ≈ **25,5 mca** a 1,08 m³/h (22,5 mca com o mínimo de 2,0 bar no aspersor).

O catálogo da bomba periférica dá só as duas pontas da curva. Entre elas, a curva desse tipo de bomba é quase uma reta (aproximação, até ter a curva do fabricante):

$$
H_b(Q) = H_{max} \left(1 - \frac{Q}{Q_{max}}\right)
$$

- **H_b(Q):** altura que a bomba dá com a vazão Q (mca).
- **H_max:** altura máxima, com vazão zero (catálogo).
- **Q_max:** vazão máxima (catálogo).

| Bomba | H_max | Q_max | H_b a 1,08 m³/h | Chega a 25,5 mca? |
|---|---|---|---|---|
| Ferrari IDB-35, ¼ cv ([anúncio 1](https://www.lojadomecanico.com.br/produto/607325/33/619/bomba-periferica-idb-35-14cv-24-mca-110220v-ferrari-aab1010024)) | 24 mca | 1,5 m³/h | 6,7 mca | não |
| Ferrari IDB-35, ¼ cv ([anúncio 2](https://www.lojadomecanico.com.br/produto/81841/33/619/bomba-d-agua-periferica-14-cv---bivolt-ferrari-idb-35-14cv)) | 28 mca | 1,8 m³/h | 11,2 mca | não |
| Ferrari IDB-50 Premium, 1 cv ([anúncio](https://www.lojadomecanico.com.br/produto/595900/33/619/bomba-dagua-periferica-idb-50-premium-1-cv-bivolt-ferrari-aab1010028)) | 60 mca | 3,0 m³/h | 38,4 mca | sim |

- **A IDB-35 não chega.** A altura máxima dela, sem vazão, é de 24 a 28 mca: praticamente a altura pedida. Para dar 1,08 m³/h a 25,5 mca, a curva teria de ser quase plana, e a da bomba periférica é íngreme. Pela reta, ela ficaria em ≈ 0,7 a 0,8 m³/h, com 1,0 a 1,3 bar no aspersor: abaixo dos 2,0 bar mínimos. Molhar um canteiro por vez (6 L/min) também não resolve: ≈ 18 a 22 mca, contra ≈ 25 mca.
- **Troca: IDB-50 Premium.** Dá ≈ 38 mca a 1,08 m³/h. Sobra pressão: sem regulador, a bomba iria a ≈ 1,27 m³/h, com ≈ 3,2 bar no aspersor (tratando o bico como orifício, vazão ∝ √p), acima dos 3,0 bar do SpinNet. Com um **regulador de pressão de ≈ 2,5 bar** na saída da bomba (os 25,5 mca), o aspersor fica em 2,3 bar e a vazão nos 18 L/min. O custo é a potência: 750 W, contra 180 W da IDB-35.

## As três perguntas do marco da Aula 7

**1. Que tenant e que caminhos?**
- Tenant `estufa`, com `fiware-servicepath: /`, porque o projeto tem uma estufa só.
- Quando houver mais de uma, a ideia é usar um caminho por estufa (`/estufa001`, `/estufa002`), com um grupo de serviço por caminho. O painel e a aplicação passariam a ler com `/#`.
- Lembrete da Aula 7: sem o cabeçalho, a leitura vale para `/#` e a gravação para `/`.

**2. Que consultas a aplicação fará?** O modelo permite todas. Conferimos estas no Orion 4.1.0:

| Para quê | Consulta |
|---|---|
| alerta de calor | `GET /v2/entities?type=Device&q=temperature>24` |
| alerta de solo seco | `GET /v2/entities?type=Device&q=soilMoisture<30` |
| alerta de estresse hídrico | `GET /v2/entities?type=Device&q=vaporPressureDeficit>1.5` |
| os nós de uma estufa (pai → filhos) | `GET /v2/entities?q=controlledAsset==urn:ngsi-ld:AgriGreenhouse:001` |
| relés ligados | `GET /v2/entities?type=Device&q=fanState==ON` |
| caixa abaixo do mínimo: bomba bloqueada | `GET /v2/entities?type=Device&q=tankWaterVolume<100` |
| bomba ligada com vazão baixa (abaixo de 12,5 L/min, ≈ 70 % dos 18 L/min de projeto) | `GET /v2/entities?type=Device&q=pumpState==ON;waterFlow<12.5` |
| lâmpadas ligadas | `GET /v2/entities?type=Device&q=lampState==ON` |
| névoa ligada com o ar já úmido (comando esquecido) | `GET /v2/entities?type=Device&q=mistState==ON;vaporPressureDeficit<0.95` |
| só medidas em °C | `GET /v2/entities?type=Device&mq=temperature.unitCode==CEL` |
| estufas perto do campus | `GET /v2/entities?type=AgriGreenhouse&georel=near;maxDistance:1000&geometry=point&coords=-23.7245,-46.5793` |

**3. Que atributos vão para o histórico, e por qual subscrição?**

| Subscrição | Entidades | Atributos |
|---|---|---|
| **"Historico da estufa para o Cygnus"** | `idPattern ".*"`, type `Device` | `temperature`, `relativeHumidity`, `vaporPressureDeficit`, `soilMoisture`, `illuminance`, `outdoorIlluminance`, `tankWaterVolume`, `waterFlow`, `fanState`, `pumpState`, `lampState`, `mistState` |
| **"Clima externo para o Cygnus"** | `urn:ngsi-ld:WeatherObserved:FEI` | `temperature`, `relativeHumidity`, `windSpeed`, `dateObserved`, `source` |

- As duas usam `attrsFormat: normalized`, a URL `http://cygnus:5050/notify` e **nenhum throttling**: no Orion ele vale para a subscrição inteira, e numa subscrição com várias entidades descarta histórico.
- Ficam fora:
  - os comandos e o resultado deles (`fanOn`, `fanOn_status`…);
  - os atributos estáticos (potências, vazões nominais, capacidade da caixa, `controlledAsset`), que não mudam com o tempo;
  - a estufa, que também não muda.
- O `TimeInstant` vai junto, nos metadados (coluna `attrMd`).

Quanto isso grava:

$$
L = n_{attr} \times \frac{3600}{\Delta t}
$$

- **L:** linhas gravadas por hora.
- **n_attr:** os atributos da subscrição.
- **Δt:** o intervalo entre leituras.

| Fonte | n_attr | Δt | L |
|---|---|---|---|
| nó da estufa | 12 | 5 s | 12 × 720 = **8.640 linhas/h** |
| clima externo | 5 | 900 s | 5 × 4 = **20 linhas/h**, no máximo |

O nó grava cerca de 207 mil linhas por dia. É o custo do esquema "uma linha por atributo, tudo em texto", que é a questão de pesquisa da Aula 8. O clima grava no máximo 20 linhas por hora: se a leitura não mudou, o Orion não notifica (conferimos), e o histórico não ganha linha repetida.

### Questão de pesquisa da Aula 8: quanto custa esse esquema?

O Cygnus grava cada atributo de cada medida numa linha de nove colunas `TEXT` (até o instante, `recvTimeTs`, é texto), numa tabela sem chave e sem índice. Medimos no MySQL 8.0 da Base com o `ferramentas/custo_cygnus.sql`, que replica o histórico real da estufa até ter 1 e 7 dias de medidas a cada 5 s. Cada linha ocupa ≈ 260 bytes, porque repete o id da entidade, o tipo, o nome do atributo e os metadados: um dia do nó (207.360 linhas) dá 54 MB, ≈ 20 GB por ano. Um banco de séries temporais guarda o nome da série uma vez e, por medida, só o par instante–valor, comprimido: no Gorilla, do Facebook, esse par cai de 16 bytes para 1,37 byte em média ([Pelkonen et al., VLDB 2015](https://www.vldb.org/pvldb/vol8/p1816-teller.pdf)), cerca de 190 vezes menos. No tempo, sem índice, toda consulta lê a tabela inteira e converte texto em número linha a linha (o `EXPLAIN` dá `type = ALL`): a mesma janela de 30 min levou ≈ 0,2 s com 1 dia de histórico e ≈ 1,2 s com 7 dias, e o painel da estufa faz 26 consultas a cada 10 s. O banco de séries temporais guarda cada série em blocos de tempo e lê só os blocos da janela, então o tempo depende do período pedido, e não de todo o histórico. Para os dias de histórico do projeto, o esquema do Cygnus basta; para meses, ele vira o gargalo.

## O clima externo: gravador, não registro

Na Base, o clima chega por **registro**: o Orion não guarda o valor e pergunta ao provedor a cada leitura. Registro não notifica, e sem notificação o Cygnus não grava (Aula 7).

Por isso, no tenant `estufa`, o `gravador-clima` faz a troca:
1. a cada 15 min, pede ao `clima-externo` o mesmo `op/query` que o Orion faria;
2. acrescenta as unidades (`CEL`, `C62`, `MTS`) e a posição;
3. grava a `WeatherObserved:FEI` no Orion com `op/update` (`append`);
4. a subscrição **"Clima externo para o Cygnus"** leva cada leitura nova ao MySQL.

**É um ou outro.** No tenant `estufa`, o clima não tem registro. Testamos os dois juntos no Orion 4.1.0: o Orion mistura as fontes. O atributo gravado sai do Orion, e o que faltar vem do provedor na hora, cada um com uma idade. O `configurar.py` recusa seguir se encontrar um registro do clima no tenant.

**Ressalva:** a Open-Meteo dá uma **estimativa de modelo** para a região, e não uma medida na estufa. Numa fase 2, um DHT22 do lado de fora (origem **medida**) resolve isso.

## Segurança do broker e experimentos (Aula 9)

O Mosquitto da estufa fala **MQTT com TLS na porta 8883**, pede **usuário e senha** e aplica uma **ACL por usuário** (`estufa/mosquitto/`). A porta 1883 continua, só para o anônimo da Base do professor:

| Usuário | Senha (no `fiware/.env`) | Pode |
|---|---|---|
| `estufa001` (a ESP32) | `MQTT_SENHA_ESP32` | publicar só as próprias medidas e respostas; ler só os próprios comandos |
| `iotagent` | `MQTT_SENHA_IOTA` | tudo |
| `monitor` | `MQTT_SENHA_MONITOR` | só ler as medidas (MQTTX, testes) |
| `teste` | `MQTT_SENHA_TESTE` | só a chave `estufateste` (`modelo-dados/testar_modelo.py`) |
| anônimo | — | só na 1883, sem TLS: o tenant da Base (`/json/ccm130/#`) e as subscrições da Aula 7 (`pel220/#`). Na 1883, quem se identifica com usuário é recusado |

**As senhas não estão no repositório.** Na primeira vez, o `subir.sh` (ou o `subir.ps1`) cria o `fiware/.env` com senhas aleatórias. O arquivo fica fora do git, e as senhas dele não mudam nas próximas vezes. Para criar o arquivo sem subir a pilha: `python3 estufa/seguranca/criar_env.py`. O Mosquitto gera o arquivo de senhas (hash PBKDF2) a cada partida, a partir desse `.env`. Sem o `.env`, o `docker compose` avisa e não sobe.

**O TLS e o certificado.** Na primeira subida, o serviço `certificados` (`estufa/certificados/gerar.sh`) cria a CA do laboratório e o certificado do broker (válido para `mosquitto`, `localhost` e `127.0.0.1`) no volume `fiware_mqtt-tls`, fora do repositório. Nas outras subidas, ele só confere a validade e renova o certificado quando faltam 30 dias. Quem conecta confere o broker com o `ca.crt`: um broker falso não recebe a senha (teste A13). Para gerar tudo de novo: `docker compose down`, `docker volume rm fiware_mqtt-tls` e `bash estufa/subir.sh`.

**Olhar as medidas no MQTTX.** Copie o certificado da CA para este computador:

```bash
docker cp mosquitto:/mosquitto/config/tls/ca.crt ca.crt
```

No MQTTX, conecte em `localhost`, porta `8883`, com **SSL/TLS** ligado, *CA signed server certificate* e o `ca.crt` acima como CA File. Entre como `monitor`, com a `MQTT_SENHA_MONITOR` do `.env`, e assine `/json/estufa/+/attrs`. Pela linha de comando: `docker exec mosquitto mosquitto_sub -h localhost -p 8883 --cafile /mosquitto/config/tls/ca.crt -u monitor -P <senha> -t '/json/estufa/+/attrs' -v`.

Além do broker:
- **Portas sem login só neste computador.** O Orion (1026), o IoT Agent (4041), o MongoDB, o MySQL e o Cygnus são publicados só no `127.0.0.1`. Scripts, Postman e `configurar.py` continuam funcionando aqui, e outra máquina da rede não chega neles. O painel (3002), a estufa 3D (3003) e o gêmeo (3004) também: o gêmeo exige o `GEMEO_TOKEN` nos `POST`, e o painel lê o MySQL com um usuário que só faz `SELECT`. Para mostrar o painel e a estufa 3D em outro aparelho: `PUBLICAR_EM=0.0.0.0 bash estufa/subir.sh`.
- **O gêmeo rejeita a medida impossível.** É o caso de uma medida fora da física, ou de um salto que o modelo não explica (mais de 6 desvios e mais de 3 °C num passo de 6 min). Ela não entra no filtro nem nas decisões, e aparece em `rejectedMeasurements` e `lastRejectedMeasurement`. Um salto de verdade se repete e se mantém: depois de 3 medidas coerentes, o gêmeo se ressincroniza. Detalhes em [`docs/modelo-ameacas.md`](../docs/modelo-ameacas.md).

**Rodar de novo não apaga os números do artigo.** Os resultados usados no artigo ficam em `estufa/experimentos/resultados/` (o `artigo/dados/LEIA-ME.md` diz de onde sai cada número). Toda rodada nova grava em `estufa/experimentos/resultados/novas/`, que fica fora do git, e o `latencia.sh` recusa um rótulo que já existe ali.

| Comando | O que faz | Resultado em |
|---|---|---|
| `bash estufa/seguranca/testar.sh` | faz o papel do atacante: medida falsa, comando falso, escuta, senha errada, espião na rede, broker falso… | na tela (28 de 28) |
| `bash estufa/experimentos/latencia.sh 100 10` | E1 e E2: latência da medida e do comando, contra a consulta periódica de 2 s. Tempo: medidas × 5 s + comandos × 2 s (100 e 10 ≈ 9 min; o artigo usou 1000 e 50, ≈ 85 min) | `resultados/novas/` |
| `bash estufa/experimentos/repetir.sh 3 200 30` | repete as defesas e a latência e mede a variação entre as execuções (`variacao.py`), ≈ 1 h | `resultados/novas/` e a tabela na tela |
| `py estufa/experimentos/persistencia.py` | erro da previsão de 1 h do gêmeo contra a persistência, no histórico do MySQL | na tela |
| `py estufa/experimentos/falhas.py` | E5: trava as quatro cargas e confere o `FALHA` dos colaterais, ≈ 10 min | `resultados/novas/falhas.json` |
| `bash estufa/experimentos/autonomia.sh` | E6: derruba o broker e conta as ações da regra local sem a rede, ≈ 2 min | `resultados/novas/autonomia.txt` |

A arquitetura, as decisões, o gêmeo, os experimentos e o modelo de ameaças estão em [`docs/`](../docs/arquitetura.md).

## Limitações e próximos passos

- **Dados simulados:** os dados vêm de uma ESP32 simulada, com física simplificada e acelerada (um relógio só, 72x) para o painel mostrar dias e ciclos em 30 min. A placa real entra no lugar dela sem mudar a plataforma, porque usa o mesmo contrato MQTT. A simulação usa a temperatura real de fora como média do dia, mas o **sol é simulado**: o dia simulado (20 min) não coincide com o dia de verdade, então a luz do teto e o clima de fora (real) podem mostrar dia e noite diferentes ao mesmo tempo. A umidade do ar segue uma regra empírica, não um balanço de vapor.
- **Potência:** é nominal, de catálogo. Falta o sensor de energia.
- **Luz em lux, não em PAR:** o BH1750 mede lux. O fator 0,0185 vale para a luz do sol; com LED, ele muda com o espectro, e o DLI das horas com lâmpadas vira aproximação. Um sensor quântico (PAR) resolve.
- **BH1750 do teto ao sol pleno:** ao meio-dia de céu limpo, a luz pode passar dos 65.535 lx do sensor. A folha de dados estende a faixa até 100.000 lx com o ajuste do tempo de medida (MTreg).
- **Calor das lâmpadas:** não entra na simulação.
- **Curva da bomba:** a conta da pressão usa a reta entre os dois pontos do catálogo (altura máxima e vazão máxima). Com a curva do fabricante, refazer o ponto de operação e o ajuste do regulador.
- **Limites da bomba:** 30/45 % ainda não foram conferidos para a alface.
- **Regra de controle:** a histerese continua **local**, na ESP32, como proteção e autonomia; o gêmeo digital (`estufa/gemeo`) lê os limites do Orion e antecipa as decisões dentro da faixa. Próximo passo: trocar as regras sobre a previsão por um controle preditivo (MPC) e a ESP32 passar a receber os limites do Orion em vez do compose.
- **Build local:** `docker compose up -d --build esp32-estufa` precisa de acesso ao PyPI (`pip install paho-mqtt`). No Codespace, funciona. O `gravador-clima` só usa a biblioteca padrão do Python.
