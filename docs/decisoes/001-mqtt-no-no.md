# 001 — O nó fala MQTT, traduzido pelo IoT Agent JSON

**Situação:** aceita · **Requisitos:** RNF1, RNF2, RNF4

## Contexto
A ESP32 precisa mandar 18 medidas a cada 5 s e receber 8 comandos (ligar e desligar os 4 acionadores). A rede da estufa pode cair, e o Wi-Fi de uma placa barata reconecta muitas vezes por dia. O Orion só fala NGSI por HTTP.

## Decisão
A ESP32 publica um JSON curto (`{"t":23.4,"h":61,...}`) no Mosquitto em `/json/estufa/estufa001/attrs`. O IoT Agent JSON traduz para NGSI, preenche `TimeInstant` e entrega ao Orion. Os comandos fazem o caminho contrário: um PATCH no Orion vira MQTT em `/estufa/estufa001/cmd`, e a ESP32 responde em `/cmdexe`.

## Alternativas
- **HTTP direto no Orion:** cada medida é uma conexão TCP com cabeçalhos de centenas de bytes, e o Orion não tem como mandar um comando para a placa, que fica atrás de NAT. A placa teria de consultar o Orion periodicamente.
- **IoT Agent UltraLight:** o payload fica ainda menor, mas é mais difícil de ler nos logs e nas aulas. Com 18 atributos, a diferença é de poucas dezenas de bytes.

## Por quê
O MQTT mantém uma conexão aberta, então o comando chega por *push*. O mapeamento de nomes curtos para atributos NGSI fica no IoT Agent (`modelo-dados/provisionamento/dispositivo.json`), e não no firmware. Medido no E1: o trajeto ESP32 → IoT Agent tem mediana de poucas dezenas de ms ([`../experimentos.md`](../experimentos.md)).

## Custo
Um serviço a mais (Mosquitto + IoT Agent) e um ponto único de falha: se o broker cair, nada chega ao Orion. A borda continua controlando (ADR [002](002-onde-decidir.md)). O broker precisa ser protegido (ADR [004](004-broker-com-senha-e-acl.md)).
