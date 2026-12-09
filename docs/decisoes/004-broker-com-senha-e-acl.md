# 004 — Broker com TLS, senha e ACL por usuário

**Situação:** aceita · **Requisitos:** RNF4 · **Ameaças:** [`../modelo-ameacas.md`](../modelo-ameacas.md)

## Contexto
O Mosquitto da Base aceitava qualquer cliente anônimo. Um teste (`estufa/seguranca/testar.sh`) mostrou que um cliente sem senha publicava 99,9 °C em nome da ESP32 e o Orion aceitava, ligava a bomba por um comando falso e escutava todas as medidas: **2 de 8 verificações passavam**.

## Decisão
- `password_file` com quatro usuários: `iotagent`, `estufa001`, `monitor` e `teste`.
- `acl_file` com o mínimo para cada um:
  - `estufa001`: só publica as próprias medidas (`attrs`) e respostas (`cmdexe`), e só lê os próprios comandos;
  - `iotagent`: lê e escreve tudo;
  - `monitor`: só lê medidas;
  - `teste`: só a chave `estufateste`, do teste do modelo de dados (`modelo-dados/testar_modelo.py`).
- Clientes anônimos ficam só no tenant da Base (`ccm130`) e nos tópicos `pel220/#` das subscrições MQTT da Aula 7, para não quebrar os exercícios da disciplina.
- As senhas ficam no `fiware/.env`, fora do git. O `subir.sh` (ou o `criar_env.py`) gera senhas aleatórias na primeira vez, e o Mosquitto gera o hash PBKDF2 a cada partida (`estufa/mosquitto/iniciar.sh`). Sem o `.env`, o Compose se recusa a subir: não existe senha padrão.

Depois da mudança, **9 de 9** (o nono caso, C3, confere que os exercícios da Aula 7 continuam funcionando).

**Complementos (9/12/2026):** as senhas saíram do repositório (risco R3). As portas sem login (Orion, IoT Agent, MongoDB, MySQL, Cygnus) passaram a ser publicadas só no `127.0.0.1` (risco R1). O gêmeo rejeita a medida que o modelo não explica, a defesa para quando a senha vaza. Com os testes novos (A7 a A9, C4): **13 de 13**.

**TLS (9/12/2026, risco R2):** com senha mas sem TLS, a senha passava em texto claro e qualquer um na rede a lia. Agora:
- o tenant da estufa fala só pela porta **8883, com TLS** (1.2 ou mais; o teste negociou 1.3). A ESP32, o IoT Agent (`IOTA_MQTT_PROTOCOL=mqtts`), o monitor e o teste do modelo de dados conferem o certificado do broker contra a **CA do laboratório**;
- o serviço `certificados` (`estufa/certificados/gerar.sh`, OpenSSL num contêiner) cria a CA e o certificado do broker (curva P-256, válido para `mosquitto`, `localhost` e `127.0.0.1`) no volume `fiware_mqtt-tls`, na primeira subida. A chave não passa pela pasta do repositório;
- a **1883** fica só para o anônimo da Base (`ccm130` e `pel220/#`), com um arquivo de senhas vazio (`per_listener_settings`): quem chega com usuário e senha é recusado. Um cliente da estufa mal configurado falha na hora, em vez de funcionar mandando a senha em claro.

Com os casos A10 a A13 (senha certa na 1883, texto claro na 8883, espião no caminho, broker falso): **17 de 17**. Depois, o mesmo teste ganhou os casos do gêmeo, do painel e das telas (A14 a A20, C5 a C8; [`modelo-ameacas.md`](../modelo-ameacas.md)): **28 de 28**.

## Alternativas
- **Só senha e ACL, sem TLS** (a primeira versão desta decisão): fechava a falsificação, o comando falso e a escuta por assinatura, mas não a captura da senha na rede (A12).
- **TLS com certificado por nó (mTLS):** além de cifrar, identifica a placa sem senha, e uma placa clonada não se passa por outra (fecha o R7). Pede emitir, guardar e revogar um certificado por placa. É o próximo passo; a CA do laboratório já existe para isso.
- **TLS terminado num proxy (stunnel, HAProxy) na frente do broker:** o Mosquitto já faz TLS sozinho, então o proxy só somaria uma peça.
- **Plugin de autenticação (go-auth, banco de usuários):** é útil com muitos nós; para um nó, é exagero.

## Por quê
A ACL fecha as três ameaças medidas (falsificação, comando falso, escuta), e o TLS fecha a captura da senha e o broker falso, sem mudar o contrato de mensagens: os tópicos e o JSON são os mesmos, só a porta e o certificado da CA mudam. A ESP32 real faz TLS com o mbedTLS do ESP-IDF (`WiFiClientSecure` no Arduino); a curva P-256 deixa o aperto de mão menor e mais rápido que RSA 2048.

## Custo
O aperto de mão TLS acontece uma vez por conexão (a conexão MQTT fica aberta), e cada mensagem ganha a cifra. Medido ([E1](../experimentos.md#o-custo-do-tls-9122026)): o broker passou de 1,6 para 1,8 ms de mediana, e a medida chega ao gêmeo em 31 ms (p95 = 82 ms; n = 200), contra 28 ms (p95 = 55 ms) sem TLS, dentro do limite de 1 s. Na placa real, o TLS ocupa memória (dezenas de kB de RAM no aperto de mão) e exige o relógio certo (NTP, que a placa já usa para o `z`) para validar o certificado. A CA é autoassinada e fica no host: quem tem acesso ao Docker do host lê a chave dela. Os certificados vencem (o do broker em 825 dias; o `gerar.sh` renova sozinho quando faltam 30). O Orion (1026) e o IoT Agent (4041) continuam sem login. Outra máquina não os alcança, mas quem está neste computador ou na rede Docker manda comandos por eles. Cada instalação precisa do seu `fiware/.env`: o `subir.sh` e o `subir.ps1` o criam.
