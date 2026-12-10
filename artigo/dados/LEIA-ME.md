# Dados do artigo

Aqui estão os dados por trás de cada número, tabela e figura do `artigo-base.docx`. Os resultados dos experimentos ficam numa pasta só, [`estufa/experimentos/resultados/`](../../estufa/experimentos/resultados/), onde os scripts gravam (antes havia uma cópia aqui, que começou a divergir: foi removida em 10/12/2026). As medidas foram feitas em 7 de dezembro de 2026, e os mesmos números estão em [`docs/experimentos.md`](../../docs/experimentos.md). Os arquivos são CSV (abrem no Excel ou no Origin) e JSON ou TXT (abrem em qualquer editor). Os instantes estão em UTC, e os tempos `*_ms` estão em milissegundos.

## De onde sai cada coisa do artigo

| No artigo | Arquivo |
|---|---|
| Figura 4 (gêmeo × medida) | `fig4-gemeo-previsao.csv` |
| Figura 5 (CDF da latência) | `estufa/experimentos/resultados/latencia-normal.csv`, `estufa/experimentos/resultados/consulta-normal.csv` e `estufa/experimentos/resultados/comandos-normal.csv` |
| Figura 6 e Tabela XI (falha forçada, E5) | `fig6-falha-forcada.csv` e `estufa/experimentos/resultados/falhas.json` |
| Tabela X (latência por trecho, E1) | `estufa/experimentos/resultados/resumo-normal.json` |
| E1 e E2 na carga 20× | `estufa/experimentos/resultados/*-carga-20x.csv` e `estufa/experimentos/resultados/resumo-carga-20x.json` |
| Tabela VII (gêmeo × persistência, E3) | o histórico do MySQL, lido por `estufa/experimentos/persistencia.py`; o resultado de 7/12 está no `docs/experimentos.md` |
| Tabela XII (segurança, E4) | `estufa/experimentos/resultados/seguranca-E4-2026-12-10.txt` (28 de 28) |
| E6 (autonomia sem a rede) | `estufa/experimentos/resultados/autonomia.txt` |

As Figuras 1 a 3 (a arquitetura, o painel e a estufa 3D) são diagramas e capturas de tela; não há dados por trás delas.

## Os arquivos

### Gráficos do artigo

- **`fig4-gemeo-previsao.csv`**: 48 h simuladas, uma linha por medida (n = 480), de 8/12 das 13h58 às 14h38 UTC. As colunas são:
  - `tempo_simulado_h`: o eixo x da figura;
  - `temperatura_medida_C`: a medida do DHT22;
  - `temperatura_prevista_1h_antes_C`: a previsão que o gêmeo fez 1 h antes para esse instante;
  - `erro_absoluto_C`: a diferença entre as duas;
  - `temperatura_externa_C`: o Open-Meteo, dado real.

  A média do `erro_absoluto_C` é o erro de 0,25 °C da legenda da Figura 4.
- **`fig6-falha-forcada.csv`**: uma linha por medida e por acionador, com o estado do `rele` (ON ou OFF) e o resultado do `colateral` (OK ou FALHA). A coluna `fase` vale A, B ou C. O valor "transição" marca o 1,5 s logo depois de cada troca de fase; essas medidas ficam fora da conta, como no `falhas.py`. Filtrando a coluna `fase` e o relé ligado, saem os números da Tabela XI:
  - fase A: 869 medidas, nenhuma com FALHA;
  - fase B: 1.523 medidas, todas com FALHA;
  - fase C: 881 medidas, nenhuma com FALHA.

### Experimentos ([`estufa/experimentos/resultados/`](../../estufa/experimentos/resultados/))

| Arquivo | O que tem |
|---|---|
| `latencia-normal.csv` | E1, uma linha por medida (n = 1000). `z_ms` é o instante em que a ESP32 publicou; `broker_ms`, `iot_agent_ms` e `notificacao_ms` são quanto tempo depois ela chegou a cada ponto |
| `consulta-normal.csv` | a linha de base do E1: cada consulta ao Orion a cada 2 s, com a medida que ela viu (`z_visto_ms`) e a idade dessa medida (`idade_ms`). Vale a primeira consulta que viu cada medida |
| `comandos-normal.csv` | E2, um comando por linha (n = 50), com o tempo de ida e volta até a confirmação |
| `resumo-normal.json` | as medianas, p95, p99, máximos e contagens do E1 e do E2: a fonte da Tabela X e do texto |
| `*-carga-20x.*` | o mesmo, com uma medida a cada 0,25 s |
| `falhas.json` | E5: por fase e por acionador, quantas medidas, quantas com o relé ligado e quantas com FALHA |
| `autonomia.txt` | E6: o log das 16 ações da regra local durante os 60 s sem o broker, e a reconexão em 1,6 s |
| `seguranca-E4-rerodado-2026-12-08.txt` | E4: a saída do teste de segurança, rodado de novo em 8/12, com o mesmo resultado de 9 de 9 |
| `seguranca-E4-2026-12-09.txt` | E4 com as defesas de 9/12 antes do TLS: senhas fora do git, portas locais e o portão do gêmeo. 13 de 13 |
| `seguranca-E4-tls-2026-12-09.txt` | E4 com o TLS na 8883 (A10 a A13: senha certa na 1883, texto claro na 8883, espião no caminho, broker falso). 17 de 17 |
| `seguranca-E4-2026-12-10.txt` | E4 completo, com o token do gêmeo, o painel só leitura e as portas locais (A14 a A20, C5 a C8). **28 de 28**. É o número que vale para o artigo |
| `convergencia-2026-12-10.txt` | a convergência do gêmeo (Aula 10): REQM de 0,083 °C e 0,118 % (n ≈ 23.700), e a previsão de 1 h sobre todo o histórico, 0,21 °C contra 1,04 °C da persistência |
| `*-tls.*` | E1 e E2 de novo com o TLS (n = 200 medidas e 30 comandos): o custo do TLS em `docs/experimentos.md` |
| `*-exec-1.*` a `*-exec-3.*`, `seguranca-exec-*.txt` | mais três execuções com o TLS (`repetir.sh`), cada uma com as defesas (17 de 17) e a latência |
| `variacao.json` | a variação entre as quatro execuções com TLS (exec-1 a exec-3 e tls): média ± desvio, faixa e CV da mediana e do p95 |
| `persistencia-E3-rerodado-2026-12-08.txt` | E3 rodado de novo em 8/12, sobre o histórico inteiro do MySQL: gêmeo 0,17 °C (n = 10.883) contra 1,04 °C da persistência (n = 11.073). **O artigo usa a execução de 7/12** (0,22 °C, n = 987); a de 8/12 mostra que o resultado se mantém com 11 vezes mais dados |

## Como gerar de novo

Da raiz do repositório, com a pilha no ar (`bash estufa/subir.sh`):

- **As Figuras 4 a 6 e os dois CSV desta pasta:** `py artigo/figuras/gerar_figuras.py`. O trecho da Figura 4 é fixo (`GEMEO_ATE` no script), para que a figura não mude a cada execução.
- **Os experimentos:** os comandos estão no apêndice do artigo e em `docs/experimentos.md`. Uma rodada nova grava em `estufa/experimentos/resultados/novas/` (fora do git) e não mexe nos arquivos desta pasta nem em `estufa/experimentos/resultados/`. A convergência: `py estufa/experimentos/convergencia.py`.
