#!/usr/bin/env bash
# PEL220 - Estufa: testa as defesas do broker (senha e ACL) contra as ameaças de docs/modelo-ameacas.md.
# Roda o teste na rede do Docker, com a imagem da ESP32 (que já tem o paho-mqtt):
#     bash estufa/seguranca/testar.sh
set -e
AQUI="$(cd "$(dirname "$0")" && pwd)"
export MSYS_NO_PATHCONV=1             # Git Bash no Windows: não converter /seguranca em C:/...
docker run --rm --network fiware_default -e PYTHONUNBUFFERED=1 \
  -v "$AQUI:/seguranca:ro" --entrypoint python pel220/esp32-estufa:1.0 /seguranca/testar_seguranca.py
