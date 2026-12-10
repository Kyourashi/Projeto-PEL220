# Modelo de ameaças

Este documento corresponde à parte de segurança do artigo (Seção III) e ao requisito RNF4 de [`arquitetura.md`](arquitetura.md). A decisão está no [ADR 004](decisoes/004-broker-com-senha-e-acl.md). O teste que verifica cada defesa é `bash estufa/seguranca/testar.sh`.

## O que proteger

| Ativo | Por que importa |
|---|---|
| Os comandos dos acionadores (`pumpOn`, `fanOn`…) | um comando falso liga a bomba (gasta a caixa) ou desliga o ventilador numa tarde quente |
| As medidas da ESP32 | uma medida falsa engana o gêmeo e a regra; o histórico vira evidência errada |
| Os limites da `AgriGreenhouse` no Orion | mudar um limite muda o que o gêmeo decide |
| O histórico (MySQL) | é a base dos experimentos e do painel |
| O gêmeo digital (porta 3004) | ele **comanda** a estufa: uma notificação falsa liga a ventilação, a bomba e a névoa |
| O seletor de modo e as falhas da estufa 3D (porta 3003) | mudam a simulação e travam cargas de propósito |

## Fronteiras de confiança

```
  [ESP32-001] ══TLS══Wi-Fi/LAN══►│ Mosquitto :8883 │══TLS══► IoT Agent ──► Orion ──► Cygnus/MySQL, gêmeo, Grafana
                ▲ fronteira 1: a rede da estufa (qualquer um no Wi-Fi alcança o broker e lê o que passa nela)
                                                    ▲ fronteira 2: as portas publicadas no host. Para a rede, só 8883 (TLS +
                                                      senha) e 1883 (só o anônimo da Base, sem dado da estufa). Só no 127.0.0.1:
                                                      1026, 4041, 27017, 3306, 5050, 3010 (clima), o gêmeo (3004) e as telas (3002, 3003)
                                                            ▲ fronteira 3: a rede Docker interna (confiável)
```

## STRIDE

| Ameaça | Exemplo na estufa | Defesa | Verificação |
|---|---|---|---|
| **S**poofing (se passar por outro) | cliente anônimo publica 99,9 °C como `estufa001` | senha no broker; anônimo só no tenant `ccm130` | A1 |
| | a ESP32 publica como outro nó | ACL: `estufa001` só escreve no próprio tópico | A5 |
| | conectar com a senha errada | `password_file` (hash PBKDF2) | A4 |
| | um broker falso (DNS ou ARP falsos) responde no lugar do Mosquitto e colhe a senha | TLS: o cliente só aceita o certificado assinado pela CA do laboratório e confere o nome `mosquitto` | A13 |
| | notificação falsa no gêmeo (`POST /notify`, como se fosse o Orion) | o gêmeo exige o cabeçalho `X-Gemeo-Token` (do `fiware/.env`), que o Orion manda pela subscrição (`httpCustom`); a 3004 só no `127.0.0.1` | A14, A15, C5 |
| **T**ampering (alterar) | comando `pumpOn` injetado no tópico de comandos | ACL: só o `iotagent` escreve em `/estufa/+/cmd` | A2, A6 |
| | alterar um limite no Orion por HTTP, de outra máquina | Orion, IoT Agent, MongoDB, MySQL e Cygnus publicados só no `127.0.0.1` | A8, A9, C4 |
| | medida falsa com a senha **certa** (nó comprometido ou senha vazada) | o gêmeo rejeita a medida que o modelo não explica: fica fora do filtro e das decisões | A7 |
| | recomeçar o gêmeo do zero (`POST /reiniciar`), trocar o modo ou travar cargas pela estufa 3D | token no `/reiniciar`; a 3003 e a 3004 só no `127.0.0.1` | A16, A20 |
| | apagar ou criar tabelas pelo painel, como visitante anônimo (a API de consulta do Grafana aceita SQL) | a fonte de dados usa `grafana_leitor`, só `SELECT` no banco `estufa`; o `root` fica só para o Cygnus | A17, C6 |
| **R**epudiation (negar que fez) | não se sabe quem mandou o comando | log do Mosquitto com o usuário (`u'iotagent'`, `u'estufa001'`); `*_status` no Orion | log |
| **I**nformation disclosure (vazar) | escutar todas as medidas da estufa | ACL: anônimo não lê `/json/estufa/#`; `monitor` só lê medidas | A3, C1 |
| | ler outros bancos pelo painel (os usuários do MySQL) | `grafana_leitor` só enxerga `estufa.*` | A18 |
| | capturar a senha (ou as medidas) na rede | TLS 1.2+ na 8883 (o teste negociou TLS 1.3); a 1883, sem TLS, recusa quem se identifica, então nenhum cliente da estufa funciona em texto claro | A10, A11, A12 |
| **D**enial of service (negar o serviço) | derrubar ou inundar o broker | a regra na borda continua sem a rede ([ADR 002](decisoes/002-onde-decidir.md)) | E6 |
| **E**levation of privilege (ganhar permissão) | um nó comum mandando comandos para os outros | ACL por usuário, mínimo necessário | A5, A6 |
| | virar admin do painel com `admin`/`admin` | a senha do admin vem do `fiware/.env` (`GRAFANA_SENHA_ADMIN`) | A19, C7 |

## Resultado do teste

`bash estufa/seguranca/testar.sh` roda 28 casos. Os de A1 a A7, A10 a A19, C1 a C3 e C5 a C8 rodam num contêiner na rede `fiware_default`, e os de A8, A9, A20 e C4 rodam no computador que publica as portas:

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
| A14 | notificação falsa no gêmeo (35 °C e solo seco), sem token | aceita: o gêmeo ligou a ventilação, a bomba e a névoa (revisão externa) | 401 |
| A15 | a mesma, com um token inventado | aceita | 401 |
| A16 | `POST /reiniciar` no gêmeo, sem token | aceito: o gêmeo recomeçava do zero | 401 |
| C5 | o Orion, com o token na subscrição, continua alimentando o gêmeo | sim | sim (medida nova em segundos) |
| C8 | `/e-se?dias=abc` | derrubava a conexão (`ValueError`) | 400, e o gêmeo segue no ar |
| A17 | `CREATE TABLE` pelo painel, como visitante anônimo | aceito (a fonte de dados usava o `root`) | recusado (`grafana_leitor` só lê) |
| A18 | ler `mysql.user` pelo painel | aceito | recusado |
| C6 | o painel continua lendo o banco `estufa` | sim | sim |
| A19 | entrar no painel como `admin`/`admin` | entrava | 401 |
| C7 | o admin entra com a senha do `fiware/.env` | — | 200 |
| A20 | gêmeo (3004), painel (3002) e estufa 3D (3003) alcançáveis pela rede | sim (`0.0.0.0`) | só `127.0.0.1` |
| | **total** | **2 de 8** na primeira medida (os casos novos entraram depois) | **28 de 28** (9/12/2026) |

Pelo IP da rede, de fora do Docker, as portas 1026, 4041, 27017, 3306, 3002, 3003, 3004 e 3010 ficaram fechadas. Continuam abertas só a 8883 (o broker da estufa, com TLS e senha) e a 1883 (só o anônimo da Base, sem dado da estufa). Para mostrar o painel e a estufa 3D a outra máquina, numa demonstração, `PUBLICAR_EM=0.0.0.0 bash estufa/subir.sh` abre a 3002 e a 3003 de propósito (o A20 passa a falhar, como aviso). Aberta assim, a estufa 3D passa a pedir a senha de controle (`ESTUFA_SENHA_CONTROLE` do `.env`) para trocar o modo ou travar uma carga: sem ela, 401 (verificado à mão em 10/12/2026). O gêmeo continua só local.

**Três cuidados de operação.** (1) O Orion roda com `-logLevel WARN`: em `DEBUG`, como na Base, o log gravaria cada notificação com os cabeçalhos, e o token do gêmeo apareceria em texto puro. (2) O `subir.sh` remove do terminal as variáveis que existem no `.env` antes de subir: no Compose, uma senha exportada no terminal vence o `.env` (e até o `--env-file`), e a pilha subiria com uma senha diferente da que os testes leem. (3) O Grafana trava o login de um usuário depois de 5 senhas erradas em 5 minutos (proteção contra força bruta). Cada rodada do teste gasta uma tentativa errada (A19); por isso o C7 roda antes do A19 e, se falhar com 401, avisa que pode ser o bloqueio.

**Como o A12 mede.** O teste põe um repasse TCP entre o cliente e o broker, como um espião na rede, e grava tudo o que o cliente manda. Pela 8883, o CONNECT vai cifrado e a senha não aparece nos bytes. O controle passa uma senha de teste pela 1883 com o mesmo repasse, e ela aparece em claro: isso prova que a captura funciona e que, sem TLS, o risco era real. O A13 usa um certificado autoassinado com os mesmos nomes do verdadeiro (`mosquitto`, `localhost`), gerado na hora pelo `testar.sh`.

**Como o A17 e o A18 medem.** O visitante anônimo do painel pode mandar qualquer SQL pela API de consulta do Grafana (`POST /api/ds/query`), não só a do painel: quem limita é o usuário do banco. O teste manda o SQL como o visitante mandaria e confere que o MySQL recusa.

Os casos C1 a C8 garantem que a defesa não quebrou o que precisa funcionar. O Mosquitto 2.0 responde 0x87 (*not authorized*) também para a senha errada, e na assinatura proibida ele aceita o SUBACK, mas não entrega as mensagens. Por isso o A3 testa a entrega, e não o SUBACK.

## Riscos que ficam

| # | Risco | Por que ficou | Próximo passo |
|---|---|---|---|
| R1 | **reduzido:** Orion (1026) e IoT Agent (4041) continuam sem login, mas agora só atendem este computador e a rede Docker (A8) | o login pede Keyrock + Wilma, que a Base não tem | Keyrock + Wilma (PEP proxy) na frente do Orion |
| R2 | **fechado:** o tenant da estufa só fala MQTT com TLS, na 8883 (A10 a A13). Ficam: a CA é do laboratório (autoassinada, no volume `fiware_mqtt-tls`), e quem tem acesso ao Docker do host lê a chave dela; a 1883 segue sem TLS, só para o anônimo da Base (`ccm130`, Aulas 6 e 7), sem nenhum dado da estufa | o certificado por nó (mTLS) pede emitir, guardar e revogar um certificado por placa | certificado por nó (mTLS), que também resolve o R7; a CA fora do host da plataforma |
| R3 | **fechado:** as senhas saíram do repositório. Cada instalação gera as suas no `fiware/.env`, que fica fora do git (`criar_env.py`, chamado pelo `subir.sh`), e o Mosquitto gera o hash a cada partida (`estufa/mosquitto/iniciar.sh`) | — | as senhas antigas continuam no histórico do git, mas não valem mais |
| R4 | **fechado:** o painel lê o MySQL com `grafana_leitor` (só `SELECT` em `estufa.*`, criado pelo serviço `mysql-leitor`), e o admin do Grafana tem a senha do `fiware/.env` (A17 a A19). Fica: o `root`/`123` da Base, que o Cygnus usa para gravar, só atende este computador e a rede Docker (A9) | a Base usa `root`/`123` | um usuário próprio para o Cygnus, só com `INSERT`/`CREATE` no banco `estufa` |
| R5 | o broker é ponto único de falha | um nó, um broker | a borda já se protege sem ele (E6); com mais nós, um broker em cluster |
| R6 | a ESP32 física: alguém com acesso à placa lê a senha da flash | o nó é simulado | criptografia da flash e *secure boot* da ESP32. Se a senha vazar, o portão do gêmeo (A7) segura o salto falso. Uma deriva lenta e plausível ele não percebe |
| R8 | **fechado:** o gêmeo (que comanda a estufa) aceitava qualquer `POST /notify` e `/reiniciar`. Agora exige o token, que o Orion manda pela subscrição, e a 3004 só atende este computador (A14 a A16, A20). O Orion não o grava mais no log (`WARN`). Fica: quem lê as subscrições do Orion vê o token (o Orion só atende este computador, R1) | o Orion não assina as notificações | trocar o token a cada partida; Keyrock + Wilma também na frente do gêmeo |
| R9 | **reduzido:** o seletor de modo e as falhas da estufa 3D não pedem senha a quem está neste computador. A 3003 só atende o `127.0.0.1`; aberta para a rede com `PUBLICAR_EM`, os `POST` exigem a senha de controle do `.env`. Fica: a senha viaja em HTTP sem TLS na rede da demonstração | é a ferramenta da demonstração (o nó físico não tem esse controle) | HTTPS na página, ou um proxy com login |
| R7 | o portão do gêmeo protege só o gêmeo: a medida falsa com a senha certa ainda chega ao Orion e ao histórico, e a regra da borda não a vê (ela usa o sensor local) | o broker não tem como distinguir a placa verdadeira da falsa com a mesma senha | marcar a medida rejeitada no histórico; certificado por nó (mTLS) |
