# 004 — Broker com senha e ACL por usuário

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

## Alternativas
- **TLS com certificado por nó (mTLS):** também cifra o tráfego e identifica a placa sem senha. Pede uma autoridade certificadora, rotação de certificados e mais memória na ESP32. É o próximo passo.
- **Plugin de autenticação (go-auth, banco de usuários):** é útil com muitos nós; para um nó, é exagero.

## Por quê
A ACL fecha as três ameaças medidas (falsificação, comando falso, escuta), sem mudar o contrato de mensagens e sem certificado na placa.

## Custo
Sem TLS, a senha passa em texto claro na rede local. O Orion (1026) e o IoT Agent (4041) continuam sem login. Outra máquina não os alcança, mas quem está neste computador ou na rede Docker manda comandos por eles. Cada instalação precisa do seu `fiware/.env`: o `subir.sh` e o `subir.ps1` o criam.
