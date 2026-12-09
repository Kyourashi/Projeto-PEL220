# Arquitetura da estufa inteligente (alface)

Este documento corresponde à Seção III do artigo e ao critério 2 da rubrica. As decisões estão em [`decisoes/`](decisoes/), uma por arquivo, cada uma com alternativa e custo.

## Problema e pergunta

A alface quer o ar entre 18 e 23 °C e o VPD entre 0,45 e 1,25 kPa (fontes no [README da estufa](../estufa/README.md#as-decisões-da-cultura-e-de-onde-vem-cada-número)); os acionadores trabalham com histerese em volta desses limites (ventilador 24/22 °C, aspersão 30/45 % de solo, névoa 1,25/0,95 kPa); a estufa pequena aquece à tarde, o solo seca e o ar fica seco perto do meio-dia. A pergunta do projeto:

> Uma estufa controlada na borda (ESP32) e acompanhada por um gêmeo digital sobre FIWARE mantém a alface nas faixas, com o atraso que o controle tolera, e percebe quando um acionador não obedece?

## Requisitos

Cada requisito tem número, para ser verificado em [`experimentos.md`](experimentos.md).

| Id | Requisito | Verificação |
|---|---|---|
| RF1 | Ventilação liga com o ar a ≥ 24 °C e desliga a ≤ 22 °C | regra na ESP32; painel (Pergunta 2) |
| RF2 | Aspersão liga com o solo a ≤ 30 % e desliga a ≥ 45 %; bloqueada com a caixa < 100 L, liberada a 150 L | regra na ESP32; modo "Caixa baixa" |
| RF3 | Lâmpadas acendem com ≤ 15 klx no teto e apagam com ≥ 20 klx; nunca de noite (< 500 lx) | regra na ESP32 |
| RF4 | Nebulização liga com VPD ≥ 1,25 kPa e desliga com ≤ 0,95 kPa | regra na ESP32 |
| RF5 | Cada acionador é confirmado por um sensor colateral a cada medida, e a divergência é publicada (`fanCheck`… = FALHA) | E5, teste de falha forçada |
| RF6 | O gêmeo prevê 1 h à frente e antecipa os comandos dentro da faixa | E3 |
| RF7 | Todo atributo do nó vai ao histórico (MySQL) e ao painel | subscrição "Historico da estufa para o Cygnus" |
| RNF1 | Medida da ESP32 até o consumidor (notificação do Orion) em ≤ 1 s no p95 | E1 |
| RNF2 | Comando do Orion até a confirmação da ESP32 em ≤ 2 s no p95 | E2 |
| RNF3 | Sem a rede, a borda continua aplicando as regras de proteção | E6 |
| RNF4 | Só a ESP32 autenticada publica as medidas da estufa; só o IoT Agent manda comandos; nenhuma senha nem medida da estufa passa em texto claro na rede | E4 ([`modelo-ameacas.md`](modelo-ameacas.md)) |
| RNF5 | Sincronização com 4 a 10 amostras por tempo de subida da estufa (Aula 2) | 5,5 amostras (τ = 15 min ventilada, uma medida a cada 6 min simulados) |
| RNF6 | A pilha sobe com um comando, seguindo só o README | `bash estufa/subir.sh` ou `estufa\subir.bat` |

**Por que 1 s e 2 s.** A ESP32 mede a cada 5 s (6 min simulados). A medida precisa chegar ao gêmeo antes da próxima, com folga para ele decidir: 1 s é 20 % do intervalo. O comando de volta tolera mais (2 s), porque a proteção já está na borda e o gêmeo só antecipa.

## Figura

O diagrama de blocos e o de sequência estão no [README da raiz](../README.md#como-funciona-diagrama). O mesmo diagrama, com os dados reais passando e o estado de cada serviço, fica em `http://localhost:3003/diagrama` depois de subir a pilha.

```
 CAMPO (borda)                     PLATAFORMA FIWARE (Docker)                         HISTÓRICO
 sensores ─► ESP32-001 ─MQTT─► Mosquitto ─► IoT Agent JSON ─NGSI─► Orion ─subscr.─► Cygnus ─► MySQL ─► Grafana
 colaterais ┘   │  ▲ (TLS, senha + ACL)                                │  ▲  └─subscr.─► Gêmeo digital
 relés ◄────────┘  └──────────── comandos (MQTT) ◄── IoT Agent ◄───────┘  └──── PATCH (estado, comandos)
                                                  clima-externo ─► gravador-clima ─► Orion
```

## Componentes e versões

| Camada | Componente | Versão | Real ou simulado |
|---|---|---|---|
| Borda | ESP32-001 com DHT22, solo capacitivo, 2× BH1750, ultrassom, medidor de vazão, tacômetro, ACS712, pressão, 4 relés | `pel220/esp32-estufa:1.0` (Python 3.12, paho-mqtt 2) | **simulado**: física da Aula 2, mesmo contrato MQTT da placa |
| Transporte | Eclipse Mosquitto | 2.0.18 | real |
| Tradução | IoT Agent JSON | 3.7.0 | real |
| Contexto | Orion Context Broker (NGSI-v2) + MongoDB | 4.1.0 + 6.0 | real |
| Histórico | Cygnus NGSI + MySQL | 3.11.0 + 8.0 | real |
| Visualização | Grafana | 10.4.0 | real |
| Gêmeo | serviço `gemeo` (Kalman, previsão, decisão) | `pel220/gemeo:1.0`, só biblioteca padrão | real (sobre dados simulados) |
| Clima | `clima-externo` (Base) + `gravador-clima` | Open-Meteo | **real**: a temperatura de fora é a de São Bernardo do Campo |
| Telas | estufa 3D, SVG e diagrama ao vivo | `pel220/estufa-3d:1.0` | real |

## Onde roda cada função

| Nível | Função | Por quê |
|---|---|---|
| Borda (ESP32) | histerese dos 4 acionadores (limites por variável de ambiente, iguais aos da `AgriGreenhouse`), proteção da bomba, conferência relé × colateral | prazo e autonomia: protege sem a rede (RNF3) |
| Névoa (gêmeo) | estimação (Kalman), previsão de 1 h e 24 h, anomalias, comandos antecipados dentro da faixa | precisa do modelo e do histórico; se cair, a borda continua |
| Nuvem (FIWARE) | estado atual (Orion), histórico (Cygnus/MySQL), painel | integra, guarda e mostra; não decide |

## Decisões

| # | Decisão | Escolha | Alternativa principal |
|---|---|---|---|
| [001](decisoes/001-mqtt-no-no.md) | Protocolo do nó | MQTT + IoT Agent JSON | HTTP direto no Orion |
| [002](decisoes/002-onde-decidir.md) | Onde decidir | regra na borda + gêmeo que antecipa | tudo no gêmeo (nuvem) |
| [003](decisoes/003-historico-cygnus-mysql.md) | Histórico | Cygnus + MySQL | QuantumLeap + CrateDB |
| [004](decisoes/004-broker-com-senha-e-acl.md) | Segurança do broker | TLS (8883) + senha + ACL por usuário | certificado por nó (mTLS) |
| [005](decisoes/005-sensores-colaterais.md) | Confirmar os acionadores | sensor colateral por acionador | confiar no estado do relé |
| [006](decisoes/006-consumidor-por-subscricao.md) | Como o gêmeo recebe as medidas | subscrição (push) | consulta periódica (polling) |
