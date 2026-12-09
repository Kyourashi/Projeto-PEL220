# Modelo de ameaças

Este documento corresponde à parte de segurança do artigo (Seção III) e ao requisito RNF4 de [`arquitetura.md`](arquitetura.md). A decisão está no [ADR 004](decisoes/004-broker-com-senha-e-acl.md). O teste que verifica cada defesa é `bash estufa/seguranca/testar.sh`.

## O que proteger

| Ativo | Por que importa |
|---|---|
| Os comandos dos acionadores (`pumpOn`, `fanOn`…) | um comando falso liga a bomba (gasta a caixa) ou desliga o ventilador numa tarde quente |
| As medidas da ESP32 | uma medida falsa engana o gêmeo e a regra; o histórico vira evidência errada |
| Os limites da `AgriGreenhouse` no Orion | mudar um limite muda o que o gêmeo decide |
| O histórico (MySQL) | é a base dos experimentos e do painel |

## Fronteiras de confiança

```
  [ESP32-001] ──Wi-Fi/LAN──►│ Mosquitto :1883 │──► IoT Agent ──► Orion ──► Cygnus/MySQL, gêmeo, Grafana
                ▲ fronteira 1: a rede da estufa (qualquer um no Wi-Fi alcança o broker)
                                             ▲ fronteira 2: as portas publicadas no host: só 1883 (com senha) e as
                                               telas (3002 a 3004) para a rede; 1026, 4041, 27017, 3306 e 5050 só no 127.0.0.1
                                                            ▲ fronteira 3: a rede Docker interna (confiável)
```

## STRIDE

| Ameaça | Exemplo na estufa | Defesa | Verificação |
|---|---|---|---|
| **S**poofing (se passar por outro) | cliente anônimo publica 99,9 °C como `estufa001` | senha no broker; anônimo só no tenant `ccm130` | A1 |
| | a ESP32 publica como outro nó | ACL: `estufa001` só escreve no próprio tópico | A5 |
| | conectar com a senha errada | `password_file` (hash PBKDF2) | A4 |
| **T**ampering (alterar) | comando `pumpOn` injetado no tópico de comandos | ACL: só o `iotagent` escreve em `/estufa/+/cmd` | A2, A6 |
| | alterar um limite no Orion por HTTP, de outra máquina | Orion, IoT Agent, MongoDB, MySQL e Cygnus publicados só no `127.0.0.1` | A8, A9, C4 |
| | medida falsa com a senha **certa** (nó comprometido ou senha vazada) | o gêmeo rejeita a medida que o modelo não explica: fica fora do filtro e das decisões | A7 |
| **R**epudiation (negar que fez) | não se sabe quem mandou o comando | log do Mosquitto com o usuário (`u'iotagent'`, `u'estufa001'`); `*_status` no Orion | log |
| **I**nformation disclosure (vazar) | escutar todas as medidas da estufa | ACL: anônimo não lê `/json/estufa/#`; `monitor` só lê medidas | A3, C1 |
| | capturar a senha na rede | **sem TLS** (risco R2) | — |
| **D**enial of service (negar o serviço) | derrubar ou inundar o broker | a regra na borda continua sem a rede ([ADR 002](decisoes/002-onde-decidir.md)) | E6 |
| **E**levation of privilege (ganhar permissão) | um nó comum mandando comandos para os outros | ACL por usuário, mínimo necessário | A5, A6 |

## Resultado do teste

`bash estufa/seguranca/testar.sh` roda 13 casos. Os de A1 a A7 e de C1 a C3 rodam num contêiner na rede `fiware_default`, e os de A8, A9 e C4 rodam no computador que publica as portas:

| # | Caso | Antes (a Base como veio) | Depois (senha + ACL, portas locais, portão no gêmeo) |
|---|---|---|---|
| A1 | medida falsa anônima | aceita (PUBACK 0x00); **o Orion mostrou 99,9 °C** | recusada (0x87); o Orion nunca mostrou |
| A2 | comando `pumpOn` anônimo | aceito | recusado (0x87) |
| A3 | escutar `/json/estufa/#` sem senha | permitido | assinatura aceita, mas 0 mensagens em 12 s |
| A4 | `estufa001` com a senha errada | conectou | recusada (CONNACK 0x87) |
| A5 | `estufa001` publicando como outro nó | aceito | recusado (0x87) |
| A6 | `estufa001` mandando comando a si mesma | aceito | recusado (0x87) |
| C1 | a ESP32 com senha continua publicando | sim | sim |
| C2 | a Base (`ccm130`) continua anônima | sim | sim |
| A7 | `estufa001`, com a senha certa, publica +8 °C de uma vez | o gêmeo assimilava (não havia portão; não medido) | o broker aceita, mas o gêmeo **rejeita**: estimativa 22,47 → 22,47 °C |
| A8 | Orion (1026) e IoT Agent (4041) alcançáveis pela rede | sim (`0.0.0.0`) | só `127.0.0.1` |
| A9 | MongoDB, MySQL e Cygnus alcançáveis pela rede | sim (`0.0.0.0`) | só `127.0.0.1` |
| C1 | a ESP32 com senha continua publicando | sim | sim |
| C2 | a Base (`ccm130`) continua anônima | sim | sim |
| C3 | as subscrições MQTT da Aula 7 (`pel220/#`) continuam anônimas | sim | sim |
| C4 | este computador continua usando o Orion (`localhost:1026`) | sim | sim |
| | **total** | **2 de 8** na primeira medida (os casos novos entraram depois) | **13 de 13** (9/12/2026) |

Pelo IP da rede, de fora do Docker, as portas 1026, 4041, 27017 e 3306 ficaram fechadas. Continuam abertas a 1883 (o broker, que pede senha) e a 3002 (o painel, só leitura para visitante).

Os casos C1 a C4 garantem que a defesa não quebrou o que precisa funcionar. O Mosquitto 2.0 responde 0x87 (*not authorized*) também para a senha errada, e na assinatura proibida ele aceita o SUBACK, mas não entrega as mensagens. Por isso o A3 testa a entrega, e não o SUBACK.

## Riscos que ficam

| # | Risco | Por que ficou | Próximo passo |
|---|---|---|---|
| R1 | **reduzido:** Orion (1026) e IoT Agent (4041) continuam sem login, mas agora só atendem este computador e a rede Docker (A8) | o login pede Keyrock + Wilma, que a Base não tem | Keyrock + Wilma (PEP proxy) na frente do Orion |
| R2 | MQTT sem TLS: a senha passa em texto claro na rede local | a ESP32 precisaria de certificado e de mais memória | listener 8883 com TLS; depois, certificado por nó (mTLS) |
| R3 | **fechado:** as senhas saíram do repositório. Cada instalação gera as suas no `fiware/.env`, que fica fora do git (`criar_env.py`, chamado pelo `subir.sh`), e o Mosquitto gera o hash a cada partida (`estufa/mosquitto/iniciar.sh`) | — | as senhas antigas continuam no histórico do git, mas não valem mais |
| R4 | **reduzido:** o MySQL (`root`/`123`) só atende este computador (A9); o Grafana (`admin`/`admin`) continua com as credenciais da Base | são da Base | trocar as credenciais |
| R5 | o broker é ponto único de falha | um nó, um broker | a borda já se protege sem ele (E6); com mais nós, um broker em cluster |
| R6 | a ESP32 física: alguém com acesso à placa lê a senha da flash | o nó é simulado | criptografia da flash e *secure boot* da ESP32. Se a senha vazar, o portão do gêmeo (A7) segura o salto falso. Uma deriva lenta e plausível ele não percebe |
| R7 | o portão do gêmeo protege só o gêmeo: a medida falsa com a senha certa ainda chega ao Orion e ao histórico, e a regra da borda não a vê (ela usa o sensor local) | o broker não tem como distinguir a placa verdadeira da falsa com a mesma senha | marcar a medida rejeitada no histórico; certificado por nó (mTLS) |
