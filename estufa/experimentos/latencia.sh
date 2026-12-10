#!/usr/bin/env bash
# PEL220 - Estufa: experimento de latência (docs/experimentos.md).
#     bash estufa/experimentos/latencia.sh [n_medidas=200] [n_comandos=30] [rotulo=data e hora]
# Tempo: n_medidas × 5 s + n_comandos × 2 s. Ex.: 100 medidas e 10 comandos ≈ 9 min; 200 e 30 ≈ 18 min;
# 1000 e 50 (como no artigo) ≈ 85 min.
# Roda na rede do Docker com a imagem da ESP32 (paho-mqtt); o Orion notifica o contêiner "latencia".
# Grava em estufa/experimentos/resultados/novas/ (fora do git): os resultados do artigo, em
# resultados/, nunca são regravados. Um rótulo que já existe em novas/ é recusado.
set -e
AQUI="$(cd "$(dirname "$0")" && pwd)"
mkdir -p "$AQUI/resultados/novas"
export MSYS_NO_PATHCONV=1             # Git Bash no Windows: não converter os caminhos do contêiner
docker rm -f latencia >/dev/null 2>&1 || true
RAIZ="$(cd "$AQUI/../.." && pwd)"
[ -f "$RAIZ/fiware/.env" ] || { echo "Falta o fiware/.env (senhas do broker): rode bash estufa/subir.sh"; exit 1; }
ENVF="$RAIZ/fiware/.env"
command -v cygpath >/dev/null && ENVF="$(cygpath -w "$ENVF")"   # Git Bash: o docker.exe quer o caminho do Windows
PROJ="${COMPOSE_PROJECT_NAME:-fiware}"   # o prefixo da rede e dos volumes do Compose (o nome da pasta fiware/)
# No Linux, o contêiner grava com o usuário de quem rodou (senão os arquivos saem com dono root).
# No Windows e no macOS, o Docker Desktop já cuida disso.
DONO=(); [ "$(uname -s)" = Linux ] && DONO=(--user "$(id -u):$(id -g)")
docker run --rm "${DONO[@]}" --name latencia --hostname latencia --network "${PROJ}_default" -e PYTHONUNBUFFERED=1 \
  --env-file "$ENVF" \
  -v "$AQUI:/experimentos:ro" -v "$AQUI/resultados/novas:/resultados" -v "${PROJ}_mqtt-tls:/tls:ro" \
  --entrypoint python pel220/esp32-estufa:1.0 /experimentos/latencia.py "${1:-200}" "${2:-30}" "${3:-$(date +%Y%m%d-%H%M)}"
