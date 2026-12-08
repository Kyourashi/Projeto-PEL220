# 006 — O gêmeo recebe as medidas por subscrição (push)

**Situação:** aceita · **Requisitos:** RNF1, RNF5

## Contexto
O gêmeo precisa de cada medida, sem perder nenhuma, para o filtro de Kalman avançar um passo por medida (RNF5: 5,5 amostras por tempo de subida).

## Decisão
O gêmeo cria uma subscrição no Orion para a `Device:ESP32-001` e recebe cada mudança em `POST /notify`. O Cygnus usa o mesmo mecanismo.

## Alternativas
- **Consulta periódica (polling) do Orion a cada 2 s:** é o que as telas 3D e SVG fazem, porque só mostram o estado atual.

## Por quê
Medido no E1, com o tempo acelerado 20x (uma medida a cada 0,25 s): a notificação chegou com mediana de ~39 ms e p95 de ~160 ms. Já o polling a cada 2 s **nunca viu 882 das 1000 medidas**, porque elas foram substituídas antes da consulta seguinte. Para um estimador que precisa de todas as amostras, o polling não serve. Ver [`../experimentos.md`](../experimentos.md).

## Custo
O gêmeo precisa estar acessível ao Orion (URL fixa na rede Docker), e a subscrição precisa ser recriada se o Orion perder o MongoDB. Se o gêmeo ficar fora do ar, o Orion marca a subscrição como `failed` e as medidas desse intervalo se perdem (o histórico do Cygnus continua). O diagrama ao vivo mostra o estado de cada subscrição.
