# 002 — A regra de proteção fica na borda; o gêmeo só antecipa

**Situação:** aceita · **Requisitos:** RF1–RF4, RF6, RNF3

## Contexto
Quatro acionadores com histerese (ventilador, aspersão, lâmpadas, névoa), mais uma proteção: a bomba não pode secar a caixa. O gêmeo digital tem um modelo que prevê 1 h à frente e pode decidir melhor. Ele roda fora da placa, e a rede pode cair.

## Decisão
- **Borda (ESP32):** histerese dos 4 acionadores, bloqueio da bomba abaixo de 100 L (só libera a 150 L, também no comando manual) e conferência relé × sensor colateral.
- **Gêmeo:** estima o estado (Kalman), prevê, detecta anomalias e manda comandos **antecipados**, sempre dentro da faixa: liga a aspersão antes de o solo chegar a 30 %, por exemplo. A borda pode recusar um comando, como o `pumpOn` com a caixa baixa.

## Alternativas
- **Tudo no gêmeo (nuvem):** um só lugar para mudar as regras, mas a estufa fica sem controle quando a rede cai, e cada decisão paga a ida e a volta (RNF2).
- **Tudo na borda, sem gêmeo:** é robusto, mas não antecipa nem enxerga as tendências (vazamento, aspersão sem efeito).

## Por quê
A proteção tem prazo curto e não pode depender da rede (RNF3, verificado no E6). A antecipação tolera segundos de atraso e precisa do modelo.

## Custo
As regras existem em dois lugares, com limites que precisam bater. O gêmeo lê os limites da `AgriGreenhouse` no Orion. A ESP32 usa os mesmos valores, mas fixados por variável de ambiente (`LIGA_VENT`, `LIGA_BOMBA`…), para não depender da rede: mudar um limite no Orion **não** muda a borda, e é preciso mudar os dois. Um conflito (o gêmeo pede para ligar e a borda recusa) aparece como `ERRO` no `*_status` do comando.
