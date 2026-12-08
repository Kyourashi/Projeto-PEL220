# 005 — Um sensor colateral por acionador

**Situação:** aceita · **Requisitos:** RF5

## Contexto
O relé dizer "ligado" não garante que a carga funcionou: o motor pode estar travado, o fusível queimado ou o bico entupido. O gêmeo até percebia algumas falhas pelo efeito (o solo não sobe), mas só depois de vários minutos.

## Decisão
Cada acionador tem um sensor que mede a própria carga:

| Acionador | Colateral | Atributo | Confirma quando |
|---|---|---|---|
| Ventilador | tacômetro (Hall) | `fanSpeed` (rpm) | > 300 rpm |
| Bomba de aspersão | medidor de vazão YF-S201 (já existia) | `waterFlow` (L/min) | > 0,5 L/min |
| Lâmpadas | ACS712 (corrente) | `lampCurrent` (A) | > 1 A |
| Névoa | transdutor de pressão | `mistPressure` (bar) | > 2 bar |

A cada medida, a ESP32 compara o relé com o colateral e publica `fanCheck`, `pumpCheck`, `lampCheck` e `mistCheck` = `OK` ou `FALHA`. O Grafana mostra quando os dois não batem, e as telas 3D, SVG e diagrama ficam vermelhas.

## Alternativas
- **Confiar no estado do relé:** sem custo de hardware, mas a falha só aparece no efeito, depois de minutos.
- **Inferir pelo efeito no gêmeo:** já existe (anomalias), mas confunde falha com perturbação, como um dia mais quente.

## Por quê
A conferência fica na borda: a falha aparece na mesma medida em que acontece (5 s), sem depender do modelo. O E5 força uma falha em cada acionador (`/api/falha`) e mostra o `FALHA` na medida seguinte.

## Custo
Quatro sensores e quatro entradas na placa. Os limiares são premissas (`LIMIAR_RPM`, `LIMIAR_VAZAO`, `LIMIAR_CORRENTE`, `LIMIAR_PRESSAO`) e precisam ser calibrados na carga real. Na partida, o motor leva alguns segundos para passar de 300 rpm: com medida a cada 5 s isso não aparece, mas apareceria com medidas mais rápidas.
