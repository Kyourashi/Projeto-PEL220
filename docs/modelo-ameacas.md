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
  [ESP32-001] ══TLS══Wi-Fi/LAN══►│ Mosquitto :8883 │══TLS══► IoT Agent ──► Orion ──► Cygnus/MySQL, gêmeo, Grafana
                ▲ fronteira 1: a rede da estufa (qualquer um no Wi-Fi alcança o broker e lê o que passa nela)
                                                    ▲ fronteira 2: as portas publicadas no host: 8883 (TLS + senha), 1883 (só o
                                                      anônimo da Base, sem dado da estufa) e as telas (3002 a 3004) para a rede;
                                                      1026, 4041, 27017, 3306 e 5050 só no 127.0.0.1
                                                            ▲ fronteira 3: a rede Docker interna (confiável)
```

## STRIDE

| Ameaça | Exemplo na estufa | Defesa | Verificação |
|---|---|---|---|
| **S**poofing (se passar por outro) | cliente anônimo publica 99,9 °C como `estufa001` | senha no broker; anônimo só no tenant `ccm130` | A1 |
| | a ESP32 publica como outro nó | ACL: `estufa001` só escreve no próprio tópico | A5 |
| | conectar com a senha errada | `password_file` (hash PBKDF2) | A4 |
| | um broker falso (DNS ou ARP falsos) responde no lugar do Mosquitto e colhe a senha | TLS: o cliente só aceita o certificado assinado pela CA do laboratório e confere o nome `mosquitto` | A13 |
| **T**ampering (alterar) | comando `pumpOn` injetado no tópico de comandos | ACL: só o `iotagent` escreve em `/estufa/+/cmd` | A2, A6 |
| | alterar um limite no Orion por HTTP, de outra máquina | Orion, IoT Agent, MongoDB, MySQL e Cygnus publicados só no `127.0.0.1` | A8, A9, C4 |
| | medida falsa com a senha **certa** (nó comprometido ou senha vazada) | o gêmeo rejeita a medida que o modelo não explica: fica fora do filtro e das decisões | A7 |
| **R**epudiation (negar que fez) | não se sabe quem mandou o comando | log do Mosquitto com o usuário (`u'iotagent'`, `u'estufa001'`); `*_status` no Orion | log |
| **I**nformation disclosure (vazar) | escutar todas as medidas da estufa | ACL: anônimo não lê `/json/estufa/#`; `monitor` só lê medidas | A3, C1 |
| | capturar a senha (ou as medidas) na rede | TLS 1.2+ na 8883 (o teste negociou TLS 1.3); a 1883, sem TLS, recusa quem se identifica, então nenhum cliente da estufa funciona em texto claro | A10, A11, A12 |
| **D**enial of service (negar o serviço) | derrubar ou inundar o broker | a regra na borda continua sem a rede ([ADR 002](decisoes/002-onde-decidir.md)) | E6 |
| **E**levation of privilege (ganhar permissão) | um nó comum mandando comandos para os outros | ACL por usuário, mínimo necessário | A5, A6 |

## Resultado do teste

`bash estufa/seguranca/testar.sh` roda 17 casos. Os de A1 a A7, A10 a A13 e C1 a C3 rodam num contêiner na rede `fiware_default`, e os de A8, A9 e C4 rodam no computador que publica as portas:

| # | Caso | Antes (a Base como veio) | Depois (TLS, senha + ACL, portas locais, portão no gêmeo) |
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
| A10 | a senha **certa** na porta sem TLS (1883) | conectava, com a senha em claro | recusada (CONNACK 0x87) |
| A11 | cliente sem TLS na porta TLS (8883) | — (não havia 8883) | nenhum CONNACK: o broker fecha a conexão |
| A12 | espião no caminho grava o que o cliente manda | a senha aparecia nos bytes (o controle pela 1883 mostra isso) | TLS 1.3, 1.734 bytes gravados, a senha não aparece |
| A13 | broker falso, com certificado fora da CA | o cliente entregava a senha a quem respondesse | o cliente recusa no aperto de mão (*self-signed certificate*); o impostor recebe 0 bytes |
| C3 | as subscrições MQTT da Aula 7 (`pel220/#`) continuam anônimas | sim | sim |
| C4 | este computador continua usando o Orion (`localhost:1026`) | sim | sim |
| | **total** | **2 de 8** na primeira medida (os casos novos entraram depois) | **17 de 17** (9/12/2026) |

Pelo IP da rede, de fora do Docker, as portas 1026, 4041, 27017 e 3306 ficaram fechadas. Continuam abertas a 8883 (o broker da estufa, com TLS e senha), a 1883 (só o anônimo da Base, sem dado da estufa) e a 3002 (o painel, só leitura para visitante).

**Como o A12 mede.** O teste põe um repasse TCP entre o cliente e o broker, como um espião na rede, e grava tudo o que o cliente manda. Pela 8883, o CONNECT vai cifrado e a senha não aparece nos bytes. O controle passa uma senha de teste pela 1883 com o mesmo repasse, e ela aparece em claro: isso prova que a captura funciona e que, sem TLS, o risco era real. O A13 usa um certificado autoassinado com os mesmos nomes do verdadeiro (`mosquitto`, `localhost`), gerado na hora pelo `testar.sh`.

Os casos C1 a C4 garantem que a defesa não quebrou o que precisa funcionar. O Mosquitto 2.0 responde 0x87 (*not authorized*) também para a senha errada, e na assinatura proibida ele aceita o SUBACK, mas não entrega as mensagens. Por isso o A3 testa a entrega, e não o SUBACK.

## Riscos que ficam

| # | Risco | Por que ficou | Próximo passo |
|---|---|---|---|
| R1 | **reduzido:** Orion (1026) e IoT Agent (4041) continuam sem login, mas agora só atendem este computador e a rede Docker (A8) | o login pede Keyrock + Wilma, que a Base não tem | Keyrock + Wilma (PEP proxy) na frente do Orion |
| R2 | **fechado:** o tenant da estufa só fala MQTT com TLS, na 8883 (A10 a A13). Ficam: a CA é do laboratório (autoassinada, no volume `fiware_mqtt-tls`), e quem tem acesso ao Docker do host lê a chave dela; a 1883 segue sem TLS, só para o anônimo da Base (`ccm130`, Aulas 6 e 7), sem nenhum dado da estufa | o certificado por nó (mTLS) pede emitir, guardar e revogar um certificado por placa | certificado por nó (mTLS), que também resolve o R7; a CA fora do host da plataforma |
| R3 | **fechado:** as senhas saíram do repositório. Cada instalação gera as suas no `fiware/.env`, que fica fora do git (`criar_env.py`, chamado pelo `subir.sh`), e o Mosquitto gera o hash a cada partida (`estufa/mosquitto/iniciar.sh`) | — | as senhas antigas continuam no histórico do git, mas não valem mais |
| R4 | **reduzido:** o MySQL (`root`/`123`) só atende este computador (A9); o Grafana (`admin`/`admin`) continua com as credenciais da Base | são da Base | trocar as credenciais |
| R5 | o broker é ponto único de falha | um nó, um broker | a borda já se protege sem ele (E6); com mais nós, um broker em cluster |
| R6 | a ESP32 física: alguém com acesso à placa lê a senha da flash | o nó é simulado | criptografia da flash e *secure boot* da ESP32. Se a senha vazar, o portão do gêmeo (A7) segura o salto falso. Uma deriva lenta e plausível ele não percebe |
| R7 | o portão do gêmeo protege só o gêmeo: a medida falsa com a senha certa ainda chega ao Orion e ao histórico, e a regra da borda não a vê (ela usa o sensor local) | o broker não tem como distinguir a placa verdadeira da falsa com a mesma senha | marcar a medida rejeitada no histórico; certificado por nó (mTLS) |
