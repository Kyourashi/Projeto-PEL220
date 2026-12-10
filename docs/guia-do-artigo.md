# Guia para escrever o artigo

Este guia reúne o que é preciso para escrever o artigo do projeto (6 a 8 páginas, modelo INOVA FEI): a pergunta, os números, as figuras e o documento de onde sai cada seção. Os números foram medidos de 7 a 10 de dezembro de 2026 (a segurança, 28 de 28, e a convergência em 10/12) e estão em [`experimentos.md`](experimentos.md); os arquivos, em `estufa/experimentos/resultados/`. **Use os números exatamente como estão lá**: o artigo, os slides e o repositório precisam bater.

## 1. O que falta entregar

Prazo: **48 h antes da apresentação**, que é no último encontro (15 min de fala + 5 min de perguntas).

| Entrega | Situação | Onde fica |
|---|---|---|
| Repositório com tag `entrega-final` | o código e os `docs/` estão prontos; falta o commit, o push e a tag | GitHub |
| **Artigo** (PDF + `.tex`) | **a fazer**, com este guia | `artigo/` no repositório |
| **Slides** (`.pptx` no template da FEI + PDF) | **a fazer** (roteiro na seção 6) | Moodle |
| **Vídeo da demonstração** (60 a 90 s, `.mp4`) | **a fazer** (roteiro na seção 7) | link no README |
| Ficha CRediT (Parte B), assinada por todos | **a fazer** | Moodle |

Também falta:
- **O modelo LaTeX:** o `main.tex` da PEL 220 e o `tcc.cls`, que estão no material da Aula 9 (`aula09-artigo-apresentacao/artigo-modelo/`). Ainda não estão no repositório.
- **Os PDFs de Alves et al. (2023) e Tancredi et al. (2025):** entram na tabela de trabalhos relacionados, mas não estão no `PEL220_referencias.zip`. Os dados deles vêm da revisão de Aghaabbasi e Ganjouei (2026); baixe os PDFs e confira as linhas deles (seção 4, II).
- **A escala de maturidade:** a Aula 10 confirmou a de Ristvej et al. (2026), a mesma do [`gemeo-digital.md`](gemeo-digital.md), que agora segue os critérios de cada nível dados na aula.
- **Os PDFs das referências** ficam fora do repositório (direitos autorais). Use o `PEL220_referencias.zip` do grupo, no Drive.

## 2. Regras do modelo (Aula 9)

- Compilar com **pdfLaTeX + Biber** (Overleaf: Novo projeto › Carregar projeto .zip). Não editar o `tcc.cls`.
- Não digitar números de seção (`\section{Arquitetura}`) nem de citação (`\cite{chave}`).
- Figuras com `[t]`; `\label` **depois** do `\caption`; no texto, `Figura~\ref{}`, nunca "a figura abaixo".
- Uma coluna tem ≈ 8 cm. Diagramas em `.pdf` (vetor), capturas em `.png`. Nenhuma captura de terminal ou de código.
- Número com unidade e espaço (28 ms, 24 °C) e vírgula decimal. Mediana e p95 sempre com o n.
- Título com até 15 palavras; resumo com até 10 linhas, sem citações e **com o resultado em número**; até 6 palavras-chave.
- No mínimo 8 referências, com DOI quando existir. Nenhum texto vermelho do modelo na entrega.
- Escrever como artigo, não como relatório: o sujeito é o sistema, e nunca "primeiro instalamos…".

## 3. A história em uma página

**Pergunta (usar igual na Introdução, na Conclusão e nos slides):**
> Uma estufa controlada na borda (ESP32) e acompanhada por um gêmeo digital sobre FIWARE mantém a alface nas faixas, com o atraso que o controle tolera, e percebe quando um acionador não obedece?

**Resposta, com números:**
- **Atraso:**
  - a medida chega ao gêmeo em **28 ms** de mediana (p95 = 55 ms; n = 1000), contra 1,06 s de quem consulta o Orion a cada 2 s;
  - o comando é confirmado em **85 ms** (p95 = 219 ms; n = 50);
  - os limites eram 1 s e 2 s.
- **Gêmeo:** prevê a temperatura de 1 h à frente com **0,22 °C** de erro médio (n = 987), contra 1,02 °C da persistência.
- **Acionadores:** os sensores colaterais acusaram **100 %** das medidas com a carga travada (1.523 de 1.523), sem nenhum alarme falso.
- **Segurança:** com TLS, senha e ACL no broker, a medida falsa que o broker anônimo aceitava foi recusada e a senha deixou de aparecer para quem escuta a rede (**28 de 28** testes, contra 2 de 8). Mesmo com a senha certa, o gêmeo rejeita o salto falso de +8 °C.
- **Autonomia:** sem a rede por 60 s (24 h simuladas), a regra local agiu 16 vezes nos limites, e a placa reconectou em 1,6 s.
- **TRL 4:** sistema integrado em laboratório, com o nó simulado.

**Sugestões de título** (até 15 palavras, sistema + resultado):
- "Gêmeo digital sobre FIWARE prevê a temperatura de uma estufa com erro de 0,22 °C"
- "Estufa de alface com controle na borda e gêmeo digital sobre FIWARE: latência de 55 ms no p95"

**Contribuições (Introdução, em lista):**
1. uma arquitetura reprodutível, com o controle na borda e o gêmeo na névoa sobre FIWARE, que sobe com um comando (Seção III);
2. um gêmeo sincronizado por filtro de Kalman, validado contra a persistência (Seção V);
3. sensores colaterais que confirmam cada acionador na própria medida (Seções III e VI);
4. a avaliação de latência, segurança e autonomia contra linhas de base (Seções VI e VII).

**Esboço do resumo** (ajustar ao título final):
> Estufas pequenas dependem de ventilação, irrigação e iluminação acionadas por regras fixas, e o relé ligado não garante que a carga funcionou. Este trabalho avalia uma estufa de alface com controle local numa ESP32 e um gêmeo digital sobre a plataforma FIWARE, que prevê o estado da próxima hora e antecipa os comandos. O nó, simulado, publica por MQTT com senha e controle de acesso; um sensor colateral confirma cada acionador. A medida chegou ao gêmeo em 28 ms de mediana (p95 = 55 ms; n = 1000), contra 1,06 s da consulta periódica; o gêmeo previu a temperatura de 1 h à frente com erro médio de 0,22 °C, contra 1,02 °C da persistência; os colaterais acusaram todas as 1.523 medidas com a carga travada, sem alarme falso. O sistema funciona integrado em laboratório (TRL 4); falta validá-lo com a placa real.

## 4. Seção por seção

O orçamento de páginas é o da Aula 9: 7,5 páginas mais a capa, sem folga.

### I · Introdução (0,75 pág.) — critério 1
Seis parágrafos: contexto (com dado e fonte) → problema → o que existe e onde falha → pergunta → contribuições → organização.
- Contexto: a alface quer o ar entre 18 e 23 °C e o VPD entre 0,45 e 1,25 kPa. As fontes estão na tabela "As decisões da cultura" do [`estufa/README.md`](../estufa/README.md#as-decisões-da-cultura-e-de-onde-vem-cada-número) (FAG, Groen Kennisnet, Vegetable Research 2023, MSU).
- Problema: uma estufa pequena aquece à tarde, o solo seca e o ar fica seco perto do meio-dia; o relé ligado não prova que a carga funcionou; a rede pode cair.

### II · Fundamentação e trabalhos relacionados (1 pág.) — critério 1
- **Conceitos** (só os que o artigo usa):
  - IoT e arquitetura (ISO/IEC 30141:2024);
  - gêmeo digital (ISO/IEC 30173:2023; Kritzinger et al. 2018: modelo, sombra e gêmeo);
  - FIWARE (Orion, IoT Agent, NGSI-v2);
  - filtro de Kalman;
  - VPD.
  - Cada conceito termina numa ponte: "neste trabalho, … na Seção IV".
- **Trabalhos relacionados**, com as obras do `PEL220_referencias.zip`, agrupadas por abordagem:
  1. **Monitoramento IoT de cultivo, sem gêmeo.**
     - Acharya et al. (2022) resumem IoT na agricultura, incluindo o monitoramento de estufas (Seção 3.6).
     - Singh et al. (2022) montam um sistema com microcontrolador PIC e nuvem ThingSpeak, que mede temperatura, umidade e solo e liga a bomba. A avaliação são as leituras mostradas no ThingSpeak e no celular ao longo de alguns dias, sem métrica de desempenho.
  2. **Gêmeo digital agrícola sobre FIWARE.**
     - Yadav et al. (2023) descrevem uma fazenda digital baseada no projeto SWAMP, cuja arquitetura usa o IoT Agent do FIWARE.
     - Alves et al. (2023) constroem um gêmeo de irrigação sobre o FIWARE que gera a prescrição diária de rega por simulação de eventos discretos.
     - Tancredi et al. (2025) usam aprendizado de máquina num gêmeo de irrigação de estufa.
  3. **Revisões que dão o padrão e a lacuna.**
     - Aghaabbasi e Ganjouei (2026): nos gêmeos de irrigação, os dados chegam por MQTT ou GPRS a plataformas como FIWARE e AWS IoT, e os modelos híbridos usam o filtro de Kalman (KF/EnKF). A revisão aponta, entre as limitações, erros de dados e a complexidade dos modelos.
     - Liu et al. (2026): o FIWARE aparece em 43 de 221 estudos (19,5 %), à frente do AWS IoT (17,2 %). Isso justifica a plataforma.
     - Whaiduzzaman et al. (2026): segurança de IIoT com gêmeo digital, para apoiar a Seção VII.

**Tabela dos trabalhos relacionados.** Confira as células marcadas com "?" no PDF antes de publicar. As linhas de Alves e Tancredi vêm da revisão de Aghaabbasi.

| Trabalho | Protocolo | Plataforma | Gêmeo? | Confirma o acionador? | Avaliação |
|---|---|---|---|---|---|
| Singh et al. (2022) | Wi-Fi para a nuvem | ThingSpeak | não | não descrito | leituras ao longo de dias, sem métrica |
| Yadav et al. (2023) | IoT Agent FIWARE (vários protocolos) | FIWARE (SWAMP) | sim, conceitual | ? | descritiva ? |
| Alves et al. (2023) | ? | FIWARE | sim (simulação de eventos discretos) | ? | economia de água ? |
| Tancredi et al. (2025) | ? | ? | sim (aprendizado de máquina) | ? | precisão da previsão |
| **Este trabalho** | MQTT (senha + ACL) | FIWARE (Orion, IoT Agent, Cygnus) | gêmeo (Kalman, comandos automáticos) | sim, sensor colateral | latência, erro de previsão, falha, segurança, autonomia |

- **Fechamento sugerido:** "Em resumo, os trabalhos levam dados de cultivo à nuvem e, nos mais recentes, a um gêmeo sobre FIWARE. Contudo, nenhum deles confirma, com um segundo sensor, que o acionador obedeceu, nem mede latência, segurança e autonomia com números. Este trabalho ocupa essa lacuna, conforme a Seção III."
  - Mantenha a frase só se a conferência dos PDFs a confirmar.

### III · Arquitetura (1,25 pág.) — critério 2, peso 15
Fonte: [`arquitetura.md`](arquitetura.md) e [`decisoes/`](decisoes/).
- **Requisitos com números:** a tabela RF1–RF7 e RNF1–RNF6 (cortar para os que a Seção VI verifica: RF5, RF6, RNF1–RNF4).
- **Figura da arquitetura** em `figure*` (duas colunas, `0.8\textwidth`). Ela está no README da raiz, em Mermaid; exportar para PDF em https://mermaid.live ou redesenhar no draw.io. A figura deve mostrar as três camadas (borda, névoa, nuvem) e o porquê de cada bloco, não um catálogo de tecnologias.
- **Tabela de decisões** com 3 ou 4 linhas (Decisão | Escolha | Alternativa | Por que esta | Custo), a partir dos ADRs:
  - 001: MQTT × HTTP;
  - 002: regra na borda × tudo no gêmeo;
  - 004: TLS + senha + ACL × certificado por nó (mTLS);
  - 005: colateral × confiar no relé.
  - A 003 (Cygnus + MySQL) e a 006 (subscrição × polling) podem entrar no texto.
- Onde roda cada função: a tabela "Onde roda cada função" do [`arquitetura.md`](arquitetura.md).

### IV · Implementação (1 pág.) — critérios 3 e 4
Fontes: [`dispositivos.md`](dispositivos.md), [`arquitetura.md`](arquitetura.md) (versões), [`modelo-dados/README.md`](../modelo-dados/README.md), [`estufa/README.md`](../estufa/README.md).
- **Real × simulado, com todas as letras.**
  - Simulados: o nó (ESP32) e a física da estufa.
  - Reais: o clima de fora (Open-Meteo, São Bernardo do Campo), o MQTT com senha e ACL, toda a plataforma, o gêmeo e as telas.
- **Tabela de versões:** Orion 4.1.0, MongoDB 6.0, IoT Agent JSON 3.7.0, Mosquitto 2.0.18, Cygnus 3.11.0, MySQL 8.0, Grafana 10.4.0, Python 3.12.
- **Modelo de dados:**
  - entidades `AgriGreenhouse:001` (limites), `Device:ESP32-001` (medidas, relés, colaterais), `DigitalTwin:Estufa-001` (saída do gêmeo) e `WeatherObserved:FEI`;
  - unidades UN/CEFACT;
  - `TimeInstant` carimbado pelo IoT Agent e `publishedAt` carimbado pela placa.
- **Painel** (Figura: `estufa/painel-estufa.png`): ele responde a três perguntas — "A estufa está bem agora?", "O controle mantém nas faixas?" e "Quanto tempo os atuadores ficam ligados?" — mais uma linha do gêmeo e uma linha "Os acionadores obedeceram?".
- Opcional: a estufa em 3D (`estufa/estufa-3d.png`).

### V · Gêmeo digital (0,75 pág.) — critério 5, peso 15
Fonte: [`gemeo-digital.md`](gemeo-digital.md).
- **Modelo:** `C·dT/dt = K·(T_fora − T) + S(t)` (Aula 2) + balanço de água do solo e da caixa + autômato dos relés.
- **Sincronização:** dois filtros de Kalman de 2 estados, um por medida, a cada 6 min simulados. São 5,5 amostras por tempo de subida (τ = 15 min), dentro das 4 a 10 da regra da Aula 2.
- **Classificação (Kritzinger):** é um **gêmeo**, porque os dois sentidos são automáticos (subscrição de ida, `PATCH` de comando de volta). Com `GEMEO_COMANDA=0`, vira sombra, o que permite comparar os dois.
- **Validação com dados não usados no ajuste:** 0,22 °C × 1,02 °C da persistência (tabela no `gemeo-digital.md`).
- **Maturidade com evidência por nível:** a tabela do `gemeo-digital.md`, na escala de Ristvej et al. (2026). Pelo critério da Aula 10, o resultado é o **nível 4 (preditivo), com o 6 (autônomo) em parte**: o 5 não conta, porque o `/e-se` não tem objetivo nem recomendação. A mesma seção traz a tabela da norma (convergência: REQM de 0,083 °C), as três perguntas do canvas, o que o gêmeo não percebe e as seis armadilhas da aula.
- **Limitação:** o modelo do gêmeo tem a mesma estrutura da física simulada, então a validação é favorável.

### VI · Avaliação experimental (1,5 pág.) — critério 6
Fonte: [`experimentos.md`](experimentos.md), já organizado como pergunta → método → métrica → linha de base → n → leitura.
- **Tabela-resumo E1–E6:** a primeira tabela do `experimentos.md`.
- **Figura:** `estufa/experimentos/resultados/figuras/cdf-normal.pdf` (uma coluna). Legenda sugerida: "Distribuição acumulada da latência na carga normal: medida até a notificação do Orion (n = 1000), medida até ser vista por uma consulta a cada 2 s (972 de 1000 vistas) e comando até a confirmação (n = 50). As linhas pontilhadas marcam os requisitos RNF1 (1 s) e RNF2 (2 s)."
- **Tabela de latência por trecho** (E1): mostra que o broker custa < 3 ms e o tempo se divide entre o IoT Agent e o Orion.
- **E5 (falha forçada):** a tabela das três fases.
- **Ameaças à validade:** a seção do mesmo nome no `experimentos.md`.

### VII · Segurança e confiabilidade (0,5 pág.) — critério 7
Fonte: [`modelo-ameacas.md`](modelo-ameacas.md).
- As ameaças mais graves (STRIDE):
  - medida falsa (*spoofing*);
  - comando falso (*tampering*);
  - escuta e captura da senha na rede (*information disclosure*).
- Defesa em camadas:
  - **broker:** TLS na 8883 (a CA do laboratório) + senha + ACL por usuário;
  - **plataforma:** portas sem login só no `127.0.0.1`;
  - **gêmeo:** rejeita a medida que o modelo não explica;
  - **segredos:** as senhas ficam fora do git, no `fiware/.env`.
- Teste: 2 de 8 → 28 de 28 (17 do broker e do gêmeo; 11 do token do gêmeo, do painel só leitura e das portas locais). A medida falsa de 99,9 °C chegava ao Orion antes e foi recusada depois. Um espião no caminho via a senha em claro pela 1883; pela 8883, com TLS 1.3, ela não aparece, e um broker falso é recusado antes de receber qualquer byte. Com a senha certa, o salto de +8 °C chega ao Orion, mas o gêmeo a rejeita.
- Pontos únicos de falha e o processo sem rede: o broker; o E6 mostra a borda funcionando sem ele.
- Riscos que ficam:
  - Orion e IoT Agent sem login, embora só neste computador;
  - a CA é autoassinada e fica no host; ainda não há certificado por placa (mTLS);
  - a medida falsa com a senha certa ainda vai para o histórico;
  - o Grafana com `admin`/`admin`.

### VIII · Conclusão (0,5 pág.) — critério 8
- **Primeira frase = resposta à pergunta, com número.** Teste da Aula 9: a última frase da Introdução e a primeira da Conclusão precisam responder uma à outra.
- **Limitações:**
  - nó e física simulados;
  - poucas execuções por condição (E1 e E2 com TLS: quatro; a mediana varia 3 % e 9 % entre elas);
  - validação do gêmeo favorável;
  - antecipar o ventilador ajuda pouco, porque o limite é físico (E3, sombra × gêmeo);
  - histórico perdido durante a queda da rede.
- **Trabalhos futuros concretos:**
  - a placa real (TRL 5);
  - certificado por placa (mTLS) e PEP proxy no Orion;
  - controle preditivo (MPC);
  - fila local na ESP32;
  - sensor de energia.
- **TRL 4**, com a evidência.

### Apêndice · Reprodutibilidade (0,25 pág.)
Repositório: https://github.com/Kyourashi/Projeto-PEL220, tag `entrega-final`.

| Gera | Comando |
|---|---|
| a pilha inteira | `bash estufa/subir.sh` (ou `estufa\subir.bat`) |
| E1 e E2 (tabelas e CDF) | `bash estufa/experimentos/latencia.sh 1000 50 normal` e `py estufa/experimentos/figuras.py normal` |
| E3 | `py estufa/experimentos/persistencia.py` |
| E4 | `bash estufa/seguranca/testar.sh` |
| E5 | `py estufa/experimentos/falhas.py 180 20` |
| E6 | `bash estufa/experimentos/autonomia.sh 60 20` |

## 5. Referências

As entradas conferidas estão prontas em BibTeX em [`referencias.bib`](referencias.bib). Copie o arquivo para a pasta do artigo.

**Do `PEL220_referencias.zip`:** autor, título, veículo, ano e DOI ou ISBN foram tirados de cada PDF.

| Obra | Onde usa | Chave no `.bib` |
|---|---|---|
| Atzori, Iera e Morabito. *The Internet of Things: A survey*. Computer Networks 54, 2787–2805, 2010. DOI 10.1016/j.comnet.2010.05.010 | I, II (o que é IoT) | `atzori2010` |
| Greengard. *The Internet of Things*. MIT Press, 2015. ISBN 978-0-262-52773-6 | I | `greengard2015` |
| Shafique et al. *IoT for Next-Generation Smart Systems…* IEEE Access 8, 23022–23040, 2020. DOI 10.1109/ACCESS.2020.2970118 | II | `shafique2020` |
| Chettri e Bera. *A Comprehensive Survey on IoT Toward 5G Wireless Systems*. IEEE IoT Journal 7(1), 16–32, 2020. DOI 10.1109/JIOT.2019.2948888 | II (latência, LPWAN) | `chettri2020` |
| Lee e Seshia. *Introduction to Embedded Systems: A Cyber-Physical Systems Approach*, 2ª ed. MIT Press, 2017. ISBN 978-0-262-53381-2 | II, IV (sistema ciberfísico, autômato dos relés) | `lee2017` |
| Acharya et al. *IoT and data analytics in smart agriculture: benefits and challenges*. Em Abraham et al. (org.), *AI, Edge and IoT-based Smart Agriculture*, Academic Press, 2022, pp. 3–16. DOI 10.1016/B978-0-12-823694-9.00013-X | I, II | `acharya2022` |
| Singh et al. *Functional framework for IoT-based agricultural system*. Mesmo livro, pp. 43–70. DOI 10.1016/B978-0-12-823694-9.00010-4 | II (relacionado) | `singh2022` |
| Yadav et al. *The convergence of digital twin, IoT, and AI: digital smart farming*. Em Dhanaraj et al. (org.), *Digital Twin for Smart Manufacturing*, Academic Press, 2023, pp. 135–144. DOI 10.1016/B978-0-323-99205-3.00007-9 | II (relacionado) | `yadav2023` |
| Aghaabbasi e Ganjouei. *Prospects of Digital Twin Systems for Smart Irrigation: A Comprehensive Review*. Water Conserv. Sci. Eng. 11, 27, 2026. DOI 10.1007/s41101-026-00492-2 | II (padrão e lacuna), V | `aghaabbasi2026` |
| Liu et al. *IoT-enabled interoperability for energy-mobility integration…* Applied Energy 411, 127611, 2026. DOI 10.1016/j.apenergy.2026.127611 | II, III (por que FIWARE) | `liu2026` |
| Ristvej et al. *Implementation Maturity Levels of Digital Twin Technology…* Smart Cities 9, 28, 2026. DOI 10.3390/smartcities9020028 | V (escala de maturidade) | `ristvej2026` |
| Whaiduzzaman et al. *Enhancing IIoT Security Using Digital Twins in Industry 5.0: A Systematic Literature Review*. Information 17, 209, 2026. DOI 10.3390/info17020209 | VII | `whaiduzzaman2026` |
| Suleimenov, Shiryayeva e Gorbunov. *Digital Twin-Based MPC for Industrial MIMO Automation*. Automation 7, 8, 2026. DOI 10.3390/automation7010008 | VIII (trabalho futuro: MPC sobre o gêmeo) | `suleimenov2026` |

**Do zip, mas fora do tema** (não cite, a não ser que o texto precise):
- Li, Wang e Liu (2026), *AI-Driven Virtual Power Plants*, Energies 19, 1084: trata de usinas virtuais de energia.
- Li, Polovina e Konur (2026), *AI-Driven Engineering Modelling and Optimization*, Algorithms 19, 93: no máximo uma frase sobre IA para otimizar, na Seção VIII.

**Fora do zip, ainda por conferir:**

| Obra | Onde usa | Situação |
|---|---|---|
| Kritzinger et al. *Digital Twin in manufacturing: a categorical literature review and classification*. IFAC-PapersOnLine 51(11), 2018. DOI 10.1016/j.ifacol.2018.08.474 | II, V | pronto (DOI da nota da Aula 9); no `.bib` |
| Alves, Maia e Lima. *Development of a Digital Twin for smart farming: irrigation management system for water saving*. J. Clean. Prod. 388, 135920, 2023. DOI 10.1016/j.jclepro.2023.135920 | II (relacionado) | dados da lista de referências de Aghaabbasi; **baixar o PDF e conferir**; no `.bib` |
| Tancredi, Preite e Vignali. *Digital twin enhanced with machine learning algorithms for irrigation management using sensor data*. Procedia Comput. Sci. 253, 2419–2427, 2025. DOI 10.1016/j.procs.2025.01.302 | II (relacionado) | idem |
| ISO/IEC 30173:2023 (gêmeo digital) e ISO/IEC 30141:2024 (arquitetura IoT) | II, III, V | normas: citar pelo número e ano |
| Tao et al. (cinco dimensões do gêmeo, 2019) | V | achar a referência exata e o DOI |
| Kalman (1960), filtro de Kalman | V | achar o DOI |
| Faixa da alface (FAG), VPD (*Vegetable Research*, 2023), DLI (Michigan State University) | I | links no `estufa/README.md`; conferir os dados |
| FIWARE / Orion (documentação) | II, IV | citar a documentação oficial com data de acesso |

Mesmo sem as obras por conferir, o zip já dá 13 referências com DOI ou ISBN, acima do mínimo de 8.

## 6. Roteiro dos slides (15 min, template da FEI)

Os títulos afirmam: lendo só os títulos, a banca entende o trabalho. Todos falam; a divisão é pelo arco.

| # | Título-afirmação (sugestão) | Conteúdo | Tempo |
|---|---|---|---|
| 1 | (o título do artigo) | integrantes, professor | — |
| 2 | Uma estufa pequena sai da faixa à tarde, e o relé ligado não prova que a carga funcionou | o problema, um dado, a pergunta | 1,5 min |
| 3 | Os trabalhos monitoram a estufa, mas poucos fecham o laço com um gêmeo validado | a tabela com "Este trabalho" | 1 min |
| 4 | A borda protege, o gêmeo antecipa e a nuvem guarda e mostra | a figura da arquitetura, os requisitos com números | 1,5 min |
| 5 | MQTT com senha, regra na borda e colateral por acionador: cada escolha tem um custo | 3 decisões com alternativa e custo | 1 min |
| 6–7 | Nó simulado, plataforma real: a medida vai da ESP32 ao painel e o comando volta | real × simulado; o **vídeo** | 3 min |
| 8 | O painel responde a três perguntas de quem opera a estufa | o painel | 1 min |
| 9 | É um gêmeo: os dois sentidos são automáticos, e ele prevê 1 h com 0,22 °C de erro | classificação, sincronização, maturidade | 1,5 min |
| 10 | A medida chega em 28 ms (p95 = 55 ms), 38 vezes mais rápido que a consulta | a CDF | 1,5 min |
| 11 | Os colaterais acusaram as 1.523 medidas com a carga travada, sem alarme falso | o E5; o E6 em uma linha | 1,5 min |
| 12 | Senha e ACL no broker recusaram a medida falsa que a conexão anônima aceitava | ameaça → defesa → teste (2/8 → 13/13) | 1 min |
| 13 | Funciona integrado em laboratório (TRL 4); falta a placa real | resposta, limitações, próximos passos | 1 min |
| 14 | Referências e obrigado; depois, slides de apoio | apoio: tabela por trecho, sombra × gêmeo, riscos que ficam | — |

Na apresentação, só títulos ≥ 28 pt e corpo ≥ 18 pt, slides numerados, sem animações decorativas. Ensaie em 14 min.

**Perguntas prováveis** (ter um slide de apoio para cada):
- "É gêmeo ou sombra?"
- "E se o broker cair?" — o E6.
- "Por que MQTT e não HTTP?" — o ADR 001 e a latência por trecho.
- "E o TLS?" — está na 8883 (ADR 004, risco R2, testes A10 a A13). "E por que não mTLS?" — pede um certificado por placa para emitir e revogar; é o próximo passo e fecha o R7.
- "O erro de 0,22 °C vale para a estufa real?" — não; a validação é favorável (limitação).

## 7. Roteiro do vídeo (60 a 90 s, `.mp4`)

Gravar com a pilha no ar (`bash estufa/subir.sh`), modo **Demonstração**, relógio visível na tela e legenda dizendo o que é real e o que é simulado.

1. (10 s) O diagrama ao vivo em `http://localhost:3003/diagrama`: a medida sai da ESP32 (simulada) e passa pelo broker, pelo IoT Agent e pelo Orion.
2. (20 s) A estufa em 3D (`http://localhost:3003`): a aspersão liga sozinha com o solo a 30 %.
3. (15 s) O painel no Grafana (`http://localhost:3002`): as faixas e a linha do gêmeo, medida × prevista.
4. (20 s) "Forçar falha" → Ventilador: o relé liga, o tacômetro marca 0 rpm, o card fica vermelho e o `fanCheck` vira FALHA no painel.
5. (10 s) O comando volta: a névoa ligada pelo gêmeo e confirmada (`commandsConfirmed`).

Subir o `.mp4` e pôr o link no README da raiz.
