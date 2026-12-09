#!/usr/bin/env bash
# PEL220 - Estufa: experimento de latência (docs/experimentos.md).
#     bash estufa/experimentos/latencia.sh [n_medidas] [n_comandos] [rotulo]
# Ex.: bash estufa/experimentos/latencia.sh 1000 50 normal     (≈ 85 min com uma medida a cada 5 s)
# Roda na rede do Docker com a imagem da ESP32 (paho-mqtt); o Orion notifica o contêiner "latencia".
# Resultados em estufa/experimentos/resultados/.
set -e
AQUI="$(cd "$(dirname "$0")" && pwd)"
mkdir -p "$AQUI/resultados"
export MSYS_NO_PATHCONV=1             # Git Bash no Windows: não converter os caminhos do contêiner
docker rm -f latencia >/dev/null 2>&1 || true
RAIZ="$(cd "$AQUI/../.." && pwd)"
[ -f "$RAIZ/fiware/.env" ] || { echo "Falta o fiware/.env (senhas do broker): rode bash estufa/subir.sh"; exit 1; }
ENVF="$RAIZ/fiware/.env"
command -v cygpath >/dev/null && ENVF="$(cygpath -w "$ENVF")"   # Git Bash: o docker.exe quer o caminho do Windows
PROJ="${COMPOSE_PROJECT_NAME:-fiware}"   # o prefixo da rede e dos volumes do Compose (o nome da pasta fiware/)
docker run --rm --name latencia --hostname latencia --network "${PROJ}_default" -e PYTHONUNBUFFERED=1 \
  --env-file "$ENVF" \
  -v "$AQUI:/experimentos:ro" -v "$AQUI/resultados:/resultados" -v "${PROJ}_mqtt-tls:/tls:ro" \
  --entrypoint python pel220/esp32-estufa:1.0 /experimentos/latencia.py "${1:-200}" "${2:-30}" "${3:-normal}"
