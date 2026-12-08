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
- As senhas entram por variável de ambiente (`MQTT_SENHA_IOTA`, `MQTT_SENHA_ESP32`), com padrão de laboratório.

Depois da mudança, **9 de 9** (o nono caso, C3, confere que os exercícios da Aula 7 continuam funcionando).

## Alternativas
- **TLS com certificado por nó (mTLS):** também cifra o tráfego e identifica a placa sem senha. Pede uma autoridade certificadora, rotação de certificados e mais memória na ESP32. É o próximo passo.
- **Plugin de autenticação (go-auth, banco de usuários):** é útil com muitos nós; para um nó, é exagero.

## Por quê
A ACL fecha as três ameaças medidas (falsificação, comando falso, escuta), sem mudar o contrato de mensagens e sem certificado na placa.

## Custo
Sem TLS, a senha passa em texto claro na rede local. As senhas de laboratório estão no repositório e precisam ser trocadas fora da aula. O Orion (1026) e o IoT Agent (4041) continuam sem autenticação: quem acessa a rede Docker manda comandos por eles.
