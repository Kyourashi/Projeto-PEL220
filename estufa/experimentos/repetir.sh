#!/usr/bin/env bash
# PEL220 - Estufa: repete o E4 (defesas) e o E1/E2 (latência) várias vezes e mede a variação
# entre as execuções (docs/experimentos.md, "Variação entre execuções").
#     bash estufa/experimentos/repetir.sh [execuções=3] [medidas=200] [comandos=30]
# Ex.: bash estufa/experimentos/repetir.sh 3 200 30     (≈ 3 × 18 min de latência + 3 × 1 min de defesas)
# Em sequência, nunca ao mesmo tempo: o teste das defesas publica medidas falsas, e a latência
# mediria o efeito delas. Grava em estufa/experimentos/resultados/novas/ (fora do git), com rótulos
# <data-hora>-exec-1, -exec-2…: os resultados do artigo (resultados/exec-*) nunca são regravados.
set -e
AQUI="$(cd "$(dirname "$0")" && pwd)"
N="${1:-3}"; MEDIDAS="${2:-200}"; COMANDOS="${3:-30}"
export MSYS_NO_PATHCONV=1
RODADA="$(date +%Y%m%d-%H%M)"
mkdir -p "$AQUI/resultados/novas"
rotulos=()
for i in $(seq 1 "$N"); do
  echo "== execução $i de $N: defesas (E4)"
  bash "$AQUI/../seguranca/testar.sh" > "$AQUI/resultados/novas/seguranca-$RODADA-exec-$i.txt" 2>&1 || true
  tail -1 "$AQUI/resultados/novas/seguranca-$RODADA-exec-$i.txt"
  echo "== execução $i de $N: latência (E1 e E2), $MEDIDAS medidas e $COMANDOS comandos"
  bash "$AQUI/latencia.sh" "$MEDIDAS" "$COMANDOS" "$RODADA-exec-$i" | tail -3
  rotulos+=("$RODADA-exec-$i")
done

# A variação entre as execuções: com o Python deste computador, ou num contêiner se não houver
PY=""
for c in python3 python py; do
  if command -v "$c" >/dev/null 2>&1 && "$c" -c "import sys" >/dev/null 2>&1; then PY="$c"; break; fi
done
if [ -n "$PY" ]; then
  (cd "$AQUI" && PYTHONUTF8=1 "$PY" variacao.py "${rotulos[@]}")   # caminho relativo: no Git Bash, o MSYS_NO_PATHCONV estraga o absoluto
else
  DONO=(); [ "$(uname -s)" = Linux ] && DONO=(--user "$(id -u):$(id -g)")   # no Linux, sem arquivo de dono root
  docker run --rm "${DONO[@]}" -e PYTHONUTF8=1 -v "$AQUI:/experimentos" --entrypoint python pel220/esp32-estufa:1.0 \
    /experimentos/variacao.py "${rotulos[@]}"
fi
