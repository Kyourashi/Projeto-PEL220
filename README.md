# Projeto PEL220 — IoT e Gêmeos Digitais

**PEL220 — Internet das Coisas e Gêmeos Digitais** · Centro Universitário FEI · Prof. Dr. Rafael Gomes Alves

Plataforma FIWARE da disciplina (Orion, IoT Agent JSON, Mosquitto, Cygnus, MySQL, Grafana), baseada no material de apoio da Aula 6.

## Subir tudo: `docker compose up`

**Precisa de:** Docker com o **Compose v2, versão 2.24 ou mais nova** (o `docker compose`, com espaço; o `docker-compose` antigo não serve: o `include` da raiz e o `!override` pedem a 2.24) e Python 3. No Windows e no Mac, o Docker Desktop já traz o Compose. Confira com `docker compose version`. Deixe uns **8 GB livres**: o Docker baixa cerca de 4 GB de imagens, que ocupam cerca de 6,5 GB no disco.

Com o Docker aberto, da raiz do repositório:

```bash
python3 estufa/seguranca/criar_env.py    # só na 1ª vez: as senhas no fiware/.env (fora do git)
docker compose up -d
```

(No Windows, o Python costuma ser `py` ou `python`.) **Sem o `fiware/.env`, o Compose não sobe:** ele para com `required variable ... is missing a value: falta o fiware/.env`, e a própria mensagem diz o que rodar. O primeiro passo existe porque as senhas não ficam no repositório ([risco R3](docs/modelo-ameacas.md)): cada instalação gera as suas, e sem elas o Compose se recusa a subir. O `docker-compose.yml` da raiz junta a Base do professor (`fiware/docker-compose.yml`, intacta) e a estufa (`fiware/docker-compose.override.yml`), e o próprio Compose cuida da ordem: o serviço `configurar` cadastra a estufa, a ESP32 e as subscrições **antes** de a ESP32 publicar (senão o IoT Agent criaria a entidade crua `Thing:estufa001`, Aula 8). Os serviços só das aulas (`esp32-simulada`, controladores, os dois Grafana da Base) ficam no perfil `base` e não sobem.

**Ou, num comando só:** `bash estufa/subir.sh` (Linux, macOS, Codespace ou Git Bash) faz os dois passos e mostra uma conferência no fim. No Windows só com o Docker Desktop, sem Git nem Python: dois cliques em `estufa\subir.bat`.

**A primeira subida demora** de 10 a 30 minutos, conforme a internet (o download das imagens). Nas próximas, com as imagens no disco, leva de 1 a 3 minutos. Depois, abra o painel em http://localhost:3002, a estufa em 3D em http://localhost:3003 e o gêmeo em http://localhost:3004/estado. Para conferir as defesas: `bash estufa/seguranca/testar.sh` (28 de 28). Para parar sem perder o histórico: `docker compose stop`.

Testado do zero, num clone limpo, em 10/12/2026, seguindo só este README: `criar_env.py` e `docker compose up -d` subiram a pilha em 84 s (com as imagens já baixadas), os 12 serviços saudáveis, 28 de 28 nas defesas e 135 de 135 no modelo de dados. O passo a passo, serviço por serviço, está em [`estufa/README.md`](estufa/README.md).

## Como funciona (diagrama)

```mermaid
flowchart LR
  subgraph CAMPO["Campo (borda)"]
    SENS["Sensores<br/>DHT22 · solo · 2× BH1750<br/>ultrassom · vazão"] --> ESP["ESP32-001 (simulada)<br/>física da estufa +<br/>regras locais"]
    ESP --> ATU["Atuadores<br/>2 ventiladores · bomba<br/>lâmpadas · nebulização"]
  end
  subgraph FIWARE["Plataforma FIWARE (Docker)"]
    MQTT["Mosquitto<br/>MQTT 8883 · TLS"]
    IOTA["IoT Agent JSON<br/>4041"]
    ORION[("Orion Context Broker<br/>1026 · tenant estufa<br/>o agora")]
    GEMEO["Gêmeo digital · 3004<br/>Kalman + modelo da Aula 2<br/>prevê 1 h e decide"]
    CLIMA["clima-externo (open-meteo)<br/>→ gravador-clima"]
  end
  subgraph APPS["Histórico e visualização"]
    CYG["Cygnus"] --> MYSQL[("MySQL · banco estufa<br/>o passado")] --> GRAF["Grafana · 3002"]
    WEB["Estufa 3D / SVG /<br/>diagrama ao vivo · 3003"]
  end
  ESP -->|"medidas (MQTT + TLS)"| MQTT
  MQTT --> IOTA
  IOTA -->|"NGSI-v2"| ORION
  ORION -.->|"comandos"| IOTA
  IOTA -.->|"MQTT"| MQTT
  MQTT -.->|"cmd"| ESP
  ORION -->|"subscrição"| GEMEO
  GEMEO -.->|"PATCH: estado e comandos"| ORION
  ORION -->|"subscrição"| CYG
  CLIMA -->|"NGSI-v2"| ORION
  ORION -->|"GET a cada 2 s"| WEB
```

Uma volta completa do laço, do sensor ao relé:

```mermaid
sequenceDiagram
  participant E as ESP32-001
  participant M as Mosquitto
  participant I as IoT Agent
  participant O as Orion
  participant G as Gêmeo digital
  participant C as Cygnus → MySQL → Grafana
  E->>M: medida (t, UR, solo, luz, caixa, vazão, relés)
  M->>I: /json/estufa/estufa001/attrs
  I->>O: atualiza Device:ESP32-001 (NGSI-v2)
  O->>C: subscrição: grava no histórico
  O->>G: subscrição: nova medida
  G->>G: Kalman corrige o estado e prevê a próxima hora
  G->>O: PATCH DigitalTwin (previsão, incerteza, erro)
  alt a previsão estoura a faixa antes da regra local
    G->>O: PATCH fanOn / pumpOn / mistOn
    O->>I: comando
    I->>M: /json/estufa/estufa001/cmd
    M->>E: liga o relé
    E->>M: próxima medida com o relé em ON
    Note over G: comando confirmado pelo estado (Aula 6)
  else dentro da faixa
    Note over E: a regra local da ESP32 decide sozinha (borda)
  end
```

O mesmo diagrama, **ao vivo**, com os dados reais passando pelas setas: `http://localhost:3003/diagrama`, depois de subir a estufa.

## Estrutura

```
fiware/          a plataforma: docker-compose.yml da Base + docker-compose.override.yml (serviços da estufa)
modelo-dados/    modelo de dados NGSI-v2 da estufa (marco da Aula 7) + teste no Orion
estufa/          o projeto rodando (alface): ESP32 simulada, gravador do clima, configuração do tenant, painel no Grafana (marco da Aula 8), estufa em 3D e o gêmeo digital (marco da Aula 9)
docs/            o projeto para o artigo (Aula 9): arquitetura.md, decisoes/, dispositivos.md, gemeo-digital.md, experimentos.md, modelo-ameacas.md
docs/aula06/     roteiro da Aula 6, material complementar e coleção Postman
docs/aula07/     roteiro da Aula 7 (Orion avançado, Cygnus, Grafana), material complementar e coleção Postman
ferramentas/     scripts auxiliares (refazer_aula7.py, custo_cygnus.sql, latencia_comando.py, concorrencia.py, gerar_colecao.py)
```

## O projeto: a estufa no ar, com painel

**Pré-requisitos:** Docker com o Compose v2.24 ou mais novo (no Windows, o Docker Desktop com WSL 2), Git e Python 3 (só a biblioteca padrão, para o `configurar.py`). No Windows, rode no **Git Bash** (vem com o Git) com o Docker Desktop aberto; o script acha o Python sozinho (`python3`, `python` ou `py`).

Da raiz do repositório, um comando sobe (ou atualiza) tudo na ordem certa (veja [Subir tudo: um comando](#subir-tudo-um-comando)):

```bash
git pull && bash estufa/subir.sh       # painel em http://localhost:3002 · estufa em 3D em http://localhost:3003 · gêmeo em http://localhost:3004/estado
```

**Num Windows só com o Docker Desktop** (sem Git, bash nem Python, como num PC de laboratório):
1. Abra o Docker Desktop e espere ele ficar pronto.
2. Baixe o projeto em https://github.com/Kyourashi/Projeto-PEL220 → botão verde **Code** → **Download ZIP**, e extraia.
3. Dê dois cliques em `estufa\subir.bat`.

O `subir.bat` chama o `estufa/subir.ps1`, que faz o mesmo que o `subir.sh`. Se o PC não tiver Python, o `configurar.py` roda num contêiner `python:3.12-alpine`, na rede do Docker da Base. No fim, a estufa em 3D abre no navegador. Na primeira vez, o Docker baixa as imagens, o que leva alguns minutos.

O passo a passo e o que cada etapa faz estão em [`estufa/README.md`](estufa/README.md).

**O broker da estufa usa TLS e pede senha.** A ESP32 e o IoT Agent falam com o Mosquitto pela porta 8883, com TLS, e conferem o certificado do broker contra a CA do laboratório, que a primeira subida cria (o serviço `certificados`). A ESP32 entra como `estufa001` e o IoT Agent como `iotagent`. A porta 1883 fica só para o anônimo, no tenant da Base (`ccm130`) e nos tópicos `pel220/#` da Aula 7. Usuários, senhas de laboratório e o teste das defesas (`bash estufa/seguranca/testar.sh`) estão em [`estufa/README.md`](estufa/README.md#segurança-do-broker-e-experimentos-aula-9).

### A documentação do projeto (Aula 9)

| Documento | Seção do artigo |
|---|---|
| [`docs/arquitetura.md`](docs/arquitetura.md) e [`docs/decisoes/`](docs/decisoes/) | III · Arquitetura: requisitos, figura, decisões |
| [`docs/dispositivos.md`](docs/dispositivos.md) | IV · Implementação: o nó, sensores, colaterais, contrato MQTT |
| [`docs/gemeo-digital.md`](docs/gemeo-digital.md) | V · Gêmeo digital: classificação, sincronização, validação, maturidade |
| [`docs/experimentos.md`](docs/experimentos.md) | VI · Avaliação: perguntas, métricas, linha de base |
| [`docs/modelo-ameacas.md`](docs/modelo-ameacas.md) | VII · Segurança: ameaças, defesas e testes |

Para escrever o artigo e os slides: [`docs/guia-do-artigo.md`](docs/guia-do-artigo.md) (a pergunta, os números, as figuras, o roteiro de cada seção, dos slides e do vídeo).

## A Base do professor, etapa por etapa (GitHub Codespaces ou máquina local com Docker)

Todos os comandos partem da pasta `fiware/`:

```bash
cd fiware
```

Esta seção é para acompanhar as Aulas 6 a 8, **uma etapa por vez**, chamando cada serviço pelo nome. Para a estufa inteira, use o `docker compose up -d` da raiz ([topo deste README](#subir-tudo-docker-compose-up)), que já põe tudo na ordem. Os serviços só das aulas (`esp32-simulada`, `controlador`, `controlador-pronto` e os Grafana das portas 3000 e 3001) estão no perfil `base`: um `up` sem nomes não os sobe, e chamados pelo nome eles sobem normalmente.

| Etapa | Comando | O que entra |
|---|---|---|
| 1 | `docker compose up -d orion` | Orion + MongoDB |
| 2 | `docker compose up -d iot-agent` | IoT Agent + Mosquitto (depois, provisionar pelo Postman) |
| 3 | `docker compose up -d --build esp32-simulada` | ESP32 simulada (DHT22 + relé) |
| 4 | — | comandos `on`/`off` pelo Orion |
| 5 | `docker compose up -d --build clima-externo` | provedor de clima (Open-Meteo) |
| 6 | `docker compose up -d cygnus` | Cygnus + MySQL (histórico) |
| 7 | `docker compose up -d grafana` | painéis (porta 3000) |
| 8 | `docker compose up -d --build controlador` | controle automático (histerese) |

Teste rápido da Etapa 1:

```bash
curl -s http://localhost:1026/version
```

Para parar: `docker compose down`. Para apagar também os dados, use `docker compose down -v`.

## A Aula 7 de novo, num comando

Num Codespace novo, ou quando o Grafana da Base volta vazio, este script refaz o que a Aula 7 montou no tenant `ccm130`, mais o exercício de antes da Aula 8:

```bash
python3 ferramentas/refazer_aula7.py
```

- cadastra a sala K501 e a ESP32 (Etapas 1 e 2) e cria a subscrição do histórico para o Cygnus (Etapa 6);
- cria no Grafana da Base (porta 3000, `admin`/`admin`) a fonte MySQL e o painel com a etiqueta `aula10`: temperatura agora, temperatura, relé e média por minuto (Etapa 7), mais a umidade e a máxima do período (exercício);
- cria a subscrição *Umidade alta via MQTT*: com `humidity>70`, o Orion avisa em `pel220/umida`;
- no fim, confere tudo como os testes das Etapas 3, 6 e 7 da coleção da Base.

Pode rodar de novo: o que já existe é conferido, e o painel é regravado (o que for mudado nele pela interface se perde).

- Para ver o aviso de umidade: `docker exec mosquitto mosquitto_sub -t 'pel220/umida' -v`.
- Para forçar um aviso: `docker exec mosquitto mosquitto_pub -t /json/ccm130/esp32001/attrs -m '{"h": 75}'`. O valor vai também para o histórico.

A questão de pesquisa da Aula 8 (o custo do esquema do Cygnus) está em [`estufa/README.md`](estufa/README.md#questão-de-pesquisa-da-aula-8-quanto-custa-esse-esquema).

## Portas

O que o `subir.sh` sobe (a estufa). "Local" = só `127.0.0.1`: outra máquina da rede não chega.

| Serviço | Porta | Quem alcança |
|---|---|---|
| Orion (NGSI-v2) | 1026 | local |
| IoT Agent (provisionamento) | 4041 | local |
| Mosquitto (MQTT) | 8883 com TLS (estufa) · 1883 sem TLS (só o anônimo da Base) | a rede |
| MongoDB | 27017 | local |
| Cygnus | 5050 / 5080 | local |
| MySQL | 3306 | local |
| Painel da estufa (Grafana) | 3002 (visitante só lê; admin com a `GRAFANA_SENHA_ADMIN` do `fiware/.env`) | local* |
| Estufa em 3D | 3003 | local* |
| Gêmeo digital | 3004 (os `POST` exigem o `GEMEO_TOKEN`) | local |
| Clima externo | 3010 | local |

\* Para mostrar a outro aparelho numa demonstração: `PUBLICAR_EM=0.0.0.0 bash estufa/subir.sh`. Aberta assim, a estufa 3D pede a `ESTUFA_SENHA_CONTROLE` do `fiware/.env` para trocar o modo ou travar uma carga.

Da Base do professor, fora da estufa (sobem só à mão, nas Aulas 6 a 8): Grafana 3000, Grafana pronto 3001, Controlador 5001 e Controlador pronto 5002.

Roteiro completo: [`docs/aula06/README.md`](docs/aula06/README.md) e [`fiware/README.md`](fiware/README.md).
