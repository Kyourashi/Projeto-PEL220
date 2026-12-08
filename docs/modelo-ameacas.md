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
                                             ▲ fronteira 2: as portas publicadas no host (1026, 4041, 3306, 3000)
                                                            ▲ fronteira 3: a rede Docker interna (confiável)
```

## STRIDE

| Ameaça | Exemplo na estufa | Defesa | Verificação |
|---|---|---|---|
| **S**poofing (se passar por outro) | cliente anônimo publica 99,9 °C como `estufa001` | senha no broker; anônimo só no tenant `ccm130` | A1 |
| | a ESP32 publica como outro nó | ACL: `estufa001` só escreve no próprio tópico | A5 |
| | conectar com a senha errada | `password_file` (hash PBKDF2) | A4 |
| **T**ampering (alterar) | comando `pumpOn` injetado no tópico de comandos | ACL: só o `iotagent` escreve em `/estufa/+/cmd` | A2, A6 |
| | alterar um limite no Orion por HTTP | **sem defesa** (risco R1) | — |
| **R**epudiation (negar que fez) | não se sabe quem mandou o comando | log do Mosquitto com o usuário (`u'iotagent'`, `u'estufa001'`); `*_status` no Orion | log |
| **I**nformation disclosure (vazar) | escutar todas as medidas da estufa | ACL: anônimo não lê `/json/estufa/#`; `monitor` só lê medidas | A3, C1 |
| | capturar a senha na rede | **sem TLS** (risco R2) | — |
| **D**enial of service (negar o serviço) | derrubar ou inundar o broker | a regra na borda continua sem a rede ([ADR 002](decisoes/002-onde-decidir.md)) | E6 |
| **E**levation of privilege (ganhar permissão) | um nó comum mandando comandos para os outros | ACL por usuário, mínimo necessário | A5, A6 |

## Resultado do teste

`bash estufa/seguranca/testar.sh` roda os 9 casos num contêiner na rede `fiware_default`:

| # | Caso | Antes (Mosquitto da Base, anônimo) | Depois (senha + ACL) |
|---|---|---|---|
| A1 | medida falsa anônima | aceita (PUBACK 0x00); **o Orion mostrou 99,9 °C** | recusada (0x87); o Orion nunca mostrou |
| A2 | comando `pumpOn` anônimo | aceito | recusado (0x87) |
| A3 | escutar `/json/estufa/#` sem senha | permitido | assinatura aceita, mas 0 mensagens em 12 s |
| A4 | `estufa001` com a senha errada | conectou | recusada (CONNACK 0x87) |
| A5 | `estufa001` publicando como outro nó | aceito | recusado (0x87) |
| A6 | `estufa001` mandando comando a si mesma | aceito | recusado (0x87) |
| C1 | a ESP32 com senha continua publicando | sim | sim |
| C2 | a Base (`ccm130`) continua anônima | sim | sim |
| C3 | as subscrições MQTT da Aula 7 (`pel220/#`) continuam anônimas | sim | sim |
| | **total** | **2 de 8** (o C3 entrou depois; com o broker aberto ele passa) | **9 de 9** |

Os casos C1, C2 e C3 garantem que a defesa não quebrou o que precisa funcionar. O Mosquitto 2.0 responde 0x87 (*not authorized*) também para a senha errada, e na assinatura proibida ele aceita o SUBACK, mas não entrega as mensagens. Por isso o A3 testa a entrega, e não o SUBACK.

## Riscos que ficam

| # | Risco | Por que ficou | Próximo passo |
|---|---|---|---|
| R1 | Orion (1026) e IoT Agent (4041) sem autenticação, publicados no host | estão na Base do professor e são usados nas aulas | Keyrock + Wilma (PEP proxy) na frente do Orion, ou publicar só em `127.0.0.1` |
| R2 | MQTT sem TLS: a senha passa em texto claro na rede local | a ESP32 precisaria de certificado e de mais memória | listener 8883 com TLS; depois, certificado por nó (mTLS) |
| R3 | senhas de laboratório no repositório (`estufa/mosquitto/senhas`, padrões no compose) | reprodutibilidade na aula | trocar por `MQTT_SENHA_IOTA`/`MQTT_SENHA_ESP32` num `.env` fora do git e gerar o `senhas` de novo (`mosquitto_passwd`) |
| R4 | MySQL (3306, `root`/`123`) e Grafana (`admin`/`admin`) com as credenciais da Base | são da Base | trocar as credenciais e não publicar o 3306 |
| R5 | o broker é ponto único de falha | um nó, um broker | a borda já se protege sem ele (E6); com mais nós, um broker em cluster |
| R6 | a ESP32 física: alguém com acesso à placa lê a senha da flash | o nó é simulado | criptografia da flash e *secure boot* da ESP32 |
