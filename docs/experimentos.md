# Experimentos

Este documento corresponde à Seção VI do artigo e ao critério 6 da rubrica. Cada experimento responde a um requisito de [`arquitetura.md`](arquitetura.md), com a métrica, a linha de base, o n e o comando que o reproduz. Os dados brutos estão em `estufa/experimentos/resultados/`.

## Configuração

| Item | Valor |
|---|---|
| Máquina | um notebook Windows 11 com Docker Desktop (WSL 2); todos os serviços no mesmo host |
| Versões | Orion 4.1.0, IoT Agent JSON 3.7.0, Mosquitto 2.0.18, Cygnus 3.11.0, MySQL 8.0, MongoDB 6.0 ([`arquitetura.md`](arquitetura.md#componentes-e-versões)) |
| Nó | ESP32 **simulada** (Python 3.12, paho-mqtt 2), com usuário e senha no broker (ADR 004) |
| Carga normal | 1 medida a cada 5 s (6 min simulados), 20 atributos por medida |
| Carga 20x | 1 medida a cada 0,25 s (modo demonstração no máximo) |
| Data | 7 de dezembro de 2026 |

## Resumo

| # | Pergunta | Requisito | Resultado | Linha de base | Atende? |
|---|---|---|---|---|---|
| E1 | Quanto tempo a medida leva da ESP32 ao consumidor? | RNF1: ≤ 1 s no p95 | **28 ms de mediana, p95 = 55 ms** (n = 1000) | consulta a cada 2 s: 1,06 s de mediana, p95 = 1,98 s | sim |
| E2 | Quanto tempo o comando leva até a confirmação? | RNF2: ≤ 2 s no p95 | **85 ms de mediana, p95 = 219 ms** (n = 50) | — | sim |
| E3 | O gêmeo prevê melhor que repetir o último valor? | RF6 | **0,22 °C** de erro médio em 1 h (n = 987) | persistência: 1,02 °C (n = 1015) | sim |
| E4 | O broker, o gêmeo e o painel recusam o atacante? | RNF4 | **28 de 28** casos | a Base como veio: 2 de 8 | sim |
| E5 | Os colaterais percebem o acionador que não obedece? | RF5 | **1.523 de 1.523** medidas com FALHA; 0 alarmes falsos em 1.750 (relé ligado, fases A e C) | relé sozinho: 0 de 1.523 | sim |
| E6 | Sem a rede, a borda continua protegendo? | RNF3 | **16 ações** da regra em 60 s sem broker (24 h simuladas) | — | sim |

## E1 · Latência da medida (RNF1)

**Pergunta.** Uma medida da ESP32 chega ao consumidor (o gêmeo) antes da próxima, com folga para decidir?

**Método.** A ESP32 põe na medida o instante em que publica (`z` → `publishedAt`, ms). O script `latencia.py` roda num contêiner na mesma rede e registra, no mesmo relógio, quatro instantes por medida:

- `z`: a ESP32 publica;
- `t1`: o broker entrega a um assinante MQTT, o usuário `monitor`;
- `t2`: o IoT Agent carimba o `TimeInstant`;
- `t3`: chega a notificação de uma subscrição no Orion, igual à do gêmeo.

**Linha de base.** Um consumidor que consulta o Orion por HTTP a cada 2 s, como fazem as telas 3D e SVG. A métrica é o tempo até a primeira consulta que vê cada medida.

```bash
bash estufa/experimentos/latencia.sh 1000 50 normal      # ~85 min; grava em resultados/novas/, sem apagar o do artigo
py estufa/experimentos/figuras.py normal                 # a figura
```

| Trecho (carga normal, n = 1000) | Mediana | p95 | p99 | Máx. |
|---|---|---|---|---|
| ESP32 → broker entrega (`t1 − z`) | 1,6 ms | 2,3 ms | 2,7 ms | 4,3 ms |
| ESP32 → IoT Agent (`t2 − z`) | 15 ms | 29 ms | 49 ms | 205 ms |
| IoT Agent → notificação (`t3 − t2`) | 14 ms | 26 ms | 42 ms | 79 ms |
| **ESP32 → notificação do Orion (`t3 − z`)** | **28 ms** | **55 ms** | 78 ms | 269 ms |
| linha de base: consulta a cada 2 s, até ver a medida (n = 972) | 1.060 ms | 1.980 ms | 2.072 ms | 2.144 ms |

- Medidas perdidas no Orion: **0 de 1000**.
- A consulta a cada 2 s **nunca viu 28** das 1000 medidas.
- O valor que a consulta mostra tem, em média, 2,6 s de idade (p95 = 4,8 s).

![CDF da latência, carga normal](../estufa/experimentos/resultados/figuras/cdf-normal.png)

**Sob carga (20x, uma medida a cada 0,25 s, n = 1000).** A notificação ficou em 39 ms de mediana e 160 ms de p95. O p99 subiu para 744 ms e o máximo para 1,3 s; uma medida se perdeu no Orion. A consulta a cada 2 s **nunca viu 882 das 1000 medidas**: com medidas mais rápidas que a consulta, o polling não serve a um estimador que precisa de todas as amostras ([ADR 006](decisoes/006-consumidor-por-subscricao.md)). Figura: `resultados/figuras/cdf-carga-20x.png`.

**Leitura.** O p95 de 55 ms usa 5,5 % do limite de 1 s e 1,1 % do intervalo entre medidas. O tempo se divide quase igualmente entre o IoT Agent e o Orion; o broker custa menos de 3 ms. A subscrição é 38 vezes mais rápida que a consulta na mediana e não perde medida.

### O custo do TLS (9/12/2026)

Os números acima foram medidos em 7/12, com o MQTT sem TLS. Depois que o broker passou a exigir TLS na 8883 ([ADR 004](decisoes/004-broker-com-senha-e-acl.md)), o mesmo script rodou de novo, mais curto (`bash estufa/experimentos/latencia.sh 200 30 tls`):

| Trecho (carga normal) | Sem TLS (n = 1000) | Com TLS (n = 200) |
|---|---|---|
| ESP32 → broker entrega | 1,6 ms (p95 = 2,3 ms) | 1,8 ms (p95 = 2,5 ms) |
| **ESP32 → notificação do Orion** | **28 ms (p95 = 55 ms)** | **31 ms (p95 = 82 ms)** |
| comando, ida e volta (E2) | 85 ms (p95 = 219 ms; n = 50) | 80 ms (p95 = 132 ms; n = 30) |
| medidas perdidas no Orion | 0 | 0 |

**Leitura.** A cifra custa uns 0,2 ms no broker. O aperto de mão acontece uma vez por conexão, que fica aberta, e não a cada medida. A notificação subiu 3 ms na mediana. O p95 subiu de 55 para 82 ms, mas o broker respondeu só por 0,2 ms disso: o resto está no IoT Agent e no Orion, que não mudaram, e a amostra é menor e de outro horário. Mesmo assim, o p95 usa 8 % do limite de 1 s (RNF1), e o comando continua dentro de 2 s (RNF2). Arquivos: `resultados/*-tls.*`.

### Variação entre execuções (9/12/2026)

Uma execução só não diz se o número se repete. Com o TLS ligado, a mesma condição rodou mais três vezes, sempre em sequência: primeiro as defesas (E4) e depois a latência (E1 e E2), porque o teste das defesas publica medidas falsas. Somando a execução `tls` acima, são **quatro execuções** de 200 medidas e 30 comandos cada:

```bash
bash estufa/experimentos/repetir.sh 3 200 30      # ~1 h; no fim, chama o variacao.py
py estufa/experimentos/variacao.py exec-1 exec-2 exec-3 tls
```

| Execução | Broker: mediana · p95 | Notificação do Orion: mediana · p95 | Comando: mediana · p95 | Defesas (E4) |
|---|---|---|---|---|
| exec-1 | 1,8 · 2,6 ms | 32 · 70 ms | 98 · 225 ms | 17 de 17 |
| exec-2 | 1,8 · 2,6 ms | 30 · 82 ms | 95 · 216 ms | 17 de 17 |
| exec-3 | 1,7 · 2,5 ms | 30 · 51 ms | 94 · 269 ms | 17 de 17 |
| tls | 1,8 · 2,5 ms | 31 · 82 ms | 80 · 132 ms | 17 de 17 (`seguranca-E4-tls-2026-12-09.txt`) |

| Trecho | Mediana entre execuções (média ± desvio; faixa; CV) | p95 entre execuções (média ± desvio; faixa; CV) | As quatro juntas |
|---|---|---|---|
| ESP32 → broker entrega | 1,8 ± 0,1 ms; 1,7–1,8; 2,8 % | 2,5 ± 0,1 ms; 2,5–2,6; 2,3 % | n = 800: 1,8 ms; p95 = 2,6 ms |
| **ESP32 → notificação do Orion** | **30,8 ± 1,0 ms**; 29,7–31,9; 3,1 % | **71 ± 14 ms**; 51–82; 20 % | n = 800: **30,5 ms; p95 = 74 ms** |
| comando, ida e volta | 92 ± 8 ms; 80–98; 8,7 % | 211 ± 57 ms; 132–269; 27 % | n = 120: 90 ms; p95 = 217 ms |

Nas quatro execuções, nenhuma medida se perdeu no Orion e nenhum comando ficou sem resposta.

**Leitura.** A mediana se repete: varia 3 % entre as execuções na medida e 9 % no comando. O p95 varia mais (20 % e 27 %), porque com 200 medidas ele depende das ~10 mais lentas, e elas vêm de picos da máquina (um notebook rodando tudo). Mesmo o **pior p95** das quatro execuções fica longe dos limites: 82 ms contra 1 s na medida (RNF1) e 269 ms contra 2 s no comando (RNF2). A conclusão não depende da execução escolhida. Arquivos: `resultados/*-exec-*.*` e `resultados/variacao.json`.

## E2 · Latência do comando (RNF2)

**Método.** `PATCH mistOff` no Orion e, em seguida, espera da notificação com `mistOff_status = OK`. O comando faz a ida e a volta completas: Orion → IoT Agent → MQTT → ESP32 → `cmdexe` → IoT Agent → Orion → notificação. São 50 comandos, um a cada 2 s, no mesmo script do E1.

| Carga | n | Mediana | p95 | Máx. | Sem resposta em 10 s |
|---|---|---|---|---|---|
| normal | 50 | **85 ms** | **219 ms** | 277 ms | 0 |
| 20x | 50 | 124 ms | 401 ms | 741 ms | 0 |

**Leitura.** O p95 fica em 11 % dos 2 s. O comando é antecipação, e a proteção está na borda (ADR 002); por isso o limite é mais largo que o da medida.

## E3 · Gêmeo × persistência (RF6)

**Pergunta.** A previsão de 1 h do gêmeo é melhor que supor que nada muda?

**Método.** Sobre o histórico do Cygnus no MySQL, e só nos trechos em tempo normal (10 medidas = 1 h simulada):

- **gêmeo:** o erro da previsão feita há 1 h contra a medida de agora (`forecastError1h`), que o filtro não tinha visto quando previu;
- **persistência:** |T(agora) − T(1 h antes)|.

```bash
py estufa/experimentos/persistencia.py
```

| Previsão de 1 h da temperatura | n | Erro médio absoluto | Mediana | p95 |
|---|---|---|---|---|
| **gêmeo** | 987 | **0,22 °C** | 0,14 °C | 0,79 °C |
| persistência | 1015 | 1,02 °C | 0,90 °C | 2,10 °C |

**Sombra × gêmeo.** O teste sem Docker (mesma semente, 4 dias, o primeiro descartado) mostra o que o comando automático muda. Os detalhes estão no [README da estufa](../estufa/README.md#o-gêmeo-digital-marco-da-aula-9).

| Média de fora | Horas > 24 °C (sombra → gêmeo) | Máxima | Energia do ventilador |
|---|---|---|---|
| 17,3 °C | 13,1 → 12,8 h | 26,4 → 26,1 °C | 15,3 → 15,6 kWh |
| 20 °C | 26,4 → 25,7 h | 28,2 → 27,6 °C | 20,7 → 20,8 kWh |

**Leitura.** A previsão é boa, mas antecipar o ventilador ajuda pouco. O limite é físico: com as constantes do curso, ventilar tira só ~60 % do calor que sobra. O ganho do gêmeo está na previsão, nas anomalias e na irrigação planejada, não em horas a menos acima de 24 °C.

## E4 · Segurança do broker (RNF4)

`bash estufa/seguranca/testar.sh` faz o papel do atacante, em 28 casos (9 na primeira rodada; A7 a A9 e C4 entraram em 9/12/2026, A10 a A13, os do TLS, no mesmo dia, e A14 a A20 e C5 a C8, os do gêmeo, do painel e das telas, depois da revisão externa). As execuções da tabela de variação acima são de antes desses últimos, com 17 casos. O detalhe de cada caso está em [`modelo-ameacas.md`](modelo-ameacas.md#resultado-do-teste).

| | Broker anônimo da Base | TLS + senha + ACL |
|---|---|---|
| medida falsa de 99,9 °C | aceita, e **o Orion mostrou** | recusada (0x87) |
| comando `pumpOn` falso | aceito | recusado |
| escuta das medidas | permitida | 0 mensagens em 12 s |
| salto de +8 °C com a senha certa | o gêmeo assimilava | o gêmeo rejeita; estimativa 22,47 → 22,47 °C |
| Orion, IoT Agent e bancos pela rede | abertos (`0.0.0.0`) | só `127.0.0.1` |
| espião no caminho (repasse TCP) | a senha aparece em claro | TLS 1.3: a senha não aparece |
| broker falso (certificado fora da CA) | o cliente entregava a senha | recusado no aperto de mão; 0 bytes ao impostor |
| notificação falsa no gêmeo, sem token | aceita: ligou ventilação, bomba e névoa | 401 |
| SQL de escrita pelo painel, anônimo | aceito (`root`) | recusado (`grafana_leitor`) |
| admin do painel com `admin`/`admin` | entrava | 401 |
| gêmeo, painel e estufa 3D pela rede | abertos (`0.0.0.0`) | só `127.0.0.1` |
| total | 2 de 8 | **28 de 28** |

### Convergência (Aula 10)

`py estufa/experimentos/convergencia.py` compara cada estimativa publicada pelo gêmeo com a medida que ele acabou de receber, no histórico do MySQL. Em 10/12/2026: REQM de 0,083 °C na temperatura e 0,118 % na umidade do solo, com cerca de 23.700 pares e viés perto de zero ([`convergencia-2026-12-10.txt`](../estufa/experimentos/resultados/convergencia-2026-12-10.txt)). A tabela da norma está em [`gemeo-digital.md`](gemeo-digital.md#a--pela-norma-isoiec-301732023-311).

## E5 · Falha forçada nos acionadores (RF5)

**Método.** Com o tempo a 20x (um dia em 60 s), o script roda três fases de 180 s (3 dias simulados cada):

- **A:** sem falha;
- **B:** as quatro cargas travadas (`/api/falha`): o relé liga, mas o motor não gira, a água não corre, a lâmpada não acende e a névoa não pressuriza;
- **C:** as cargas consertadas.

A conta, por acionador, é das medidas com o relé ligado e quantas delas vieram com `FALHA`. O `recvTime` do Cygnus chega centenas de ms depois da publicação, então o 1,5 s logo depois de cada troca de fase fica fora da conta. O log da ESP32 mostra o `FALHA` já na primeira medida depois da troca.

```bash
py estufa/experimentos/falhas.py 180 20
```

| Acionador | A: relé ON / com FALHA | B: relé ON / com FALHA | C: relé ON / com FALHA | FALHA com o relé OFF |
|---|---|---|---|---|
| ventilador | 491 / 0 | 512 / **512** | 492 / 0 | 0 |
| bomba | 4 / 0 | 467 / **467** | 9 / 0 | 0 |
| lâmpadas | 89 / 0 | 87 / **87** | 87 / 0 | 0 |
| névoa | 285 / 0 | 457 / **457** | 293 / 0 | 0 |

**Leitura.**
- A conferência na borda acusa a carga travada na mesma medida em que o relé liga, e para de acusar na primeira medida depois do conserto.
- Sem falha, não deu nenhum alarme falso.
- Na fase B, a bomba ficou ligada 467 medidas: sem água, o solo não sobe e a regra não a desliga. O `pumpCheck = FALHA` é o que avisa que a aspersão não está acontecendo.
- O sensor simulado responde na hora. Uma carga real tem partida (o motor leva segundos para passar de 300 rpm), e o limiar precisaria de uma tolerância de uma ou duas medidas.

## E6 · Autonomia sem a rede (RNF3)

**Método.** Com o tempo a 20x, o script para o Mosquitto por 60 s (24 h simuladas) e conta, no log da ESP32, as ações da regra local nesse intervalo. Depois religa o broker e confere a reconexão e a volta das medidas ao Orion.

```bash
bash estufa/experimentos/autonomia.sh 60 20
```

| Item | Resultado |
|---|---|
| medidas feitas pela ESP32 sem o broker | 256 |
| ações da regra local | **16**: 10 da névoa (liga com VPD de 1,26 a 1,33 kPa, desliga com 0,84 a 0,94 kPa), 4 das lâmpadas (acendem com 14,5 klx e 848 lx no teto, apagam com 20,8 klx e à noite) e 2 do ventilador (desliga a 21,9 °C, liga a 24,3 °C); o log está em `resultados/autonomia.txt` |
| Orion durante a queda | parado na última medida (esperado) |
| depois de religar | a ESP32 reconectou em **1,6 s**; a primeira medida chegou ao histórico ~5 s depois de o broker voltar |

**O experimento achou um defeito.** Na primeira execução, a ESP32 levou **19 s** para reconectar: o paho dobra a espera entre tentativas até 120 s, e depois de 1 min fora já esperava ~16 s. Com `reconnect_delay_set(1, 5)` (no máximo o intervalo entre medidas), a reconexão caiu para 1,6 s, e o resultado acima é dessa segunda execução.

**Leitura.** Sem a plataforma, a estufa continua controlada nos mesmos limites; perde-se o histórico desse intervalo, porque as medidas da queda não são guardadas para reenviar, e o gêmeo trata o buraco como medidas perdidas. A placa real precisaria de uma fila local para não perder o histórico.

## Ameaças à validade

- **Nó simulado.** A latência da rede Wi-Fi até o broker não entra; com a placa real, somam-se alguns ms a dezenas de ms, mais o efeito das reconexões. Os sensores simulados não têm a dinâmica da carga real (E5).
- **Um só host.** Todos os serviços dividem a mesma CPU e o mesmo relógio. Isso é bom para medir (não há erro de sincronização entre relógios), mas a latência é a de uma pilha num notebook, não a de um servidor com rede entre os serviços.
- **Poucas execuções por condição.** O E1 e o E2 sem TLS rodaram uma vez (n = 1000 medidas, 50 comandos). Com TLS, rodaram quatro vezes (n = 200 e 30 cada), e a variação entre elas está medida (mediana: CV de 3 % e 9 %). O E3, o E5 e o E6 rodaram uma vez cada; o E3 foi repetido em 8/12 sobre todo o histórico e manteve o resultado.
- **Linha de base da consulta.** A consulta a cada 2 s é a das telas; um consumidor que consultasse mais rápido veria mais medidas, com mais carga no Orion.
- **Validação do gêmeo favorável.** O modelo do gêmeo tem a mesma estrutura da física simulada (E3); o erro com a estufa real será maior.
- **Comando único.** O E2 usou só o `mistOff`; os outros comandos fazem o mesmo caminho.
