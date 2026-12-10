#!/usr/bin/env bash
# E6 · Sem a rede, a borda continua protegendo a estufa? (RNF3)
#
#   bash estufa/experimentos/autonomia.sh [segundos_sem_broker] [fator]
#
# Acelera a simulação (padrão 20x: um dia simulado em 60 s), derruba o Mosquitto
# (a ESP32 perde o caminho até a plataforma) e conta, no log da ESP32, quantas vezes
# a regra local mexeu nos relés durante a queda. Depois religa o broker e confere que a
# ESP32 reconectou e que o Orion voltou a receber medidas. Grava resultados/novas/autonomia.txt
# (fora do git): o resultado do artigo, em resultados/autonomia.txt, nunca é regravado.
set -euo pipefail
cd "$(dirname "$0")/../.."
QUEDA="${1:-60}"
FATOR="${2:-20}"
SAIDA="estufa/experimentos/resultados/novas/autonomia.txt"
mkdir -p "$(dirname "$SAIDA")"
ORION="http://localhost:1026/v2/entities/urn:ngsi-ld:Device:ESP32-001/attrs/TimeInstant/value"
TENANT=(-H "fiware-service: estufa" -H "fiware-servicepath: /")

SENHA=$(grep -E '^ESTUFA_SENHA_CONTROLE=' fiware/.env 2>/dev/null | cut -d= -f2- | tr -d '\r')   # só vale com PUBLICAR_EM
curl -s -X POST localhost:3003/api/modo -H 'Content-Type: application/json' -H "X-Controle-Senha: $SENHA" \
  -d "{\"modo\":\"demo\",\"fator\":$FATOR}" > /dev/null
sleep 10

inicio=$(date -u +%Y-%m-%dT%H:%M:%SZ)
docker stop mosquitto > /dev/null
sleep 1
antes=$(curl -s "${TENANT[@]}" "$ORION")                    # a última medida que chegou
echo "broker parado às $inicio; esperando ${QUEDA}s"
sleep "$QUEDA"
durante=$(curl -s "${TENANT[@]}" "$ORION")
fim=$(date -u +%Y-%m-%dT%H:%M:%SZ)
docker start mosquitto > /dev/null
volta=$(date -u +%s.%N)
sleep 20
depois=$(curl -s "${TENANT[@]}" "$ORION")

log=$(docker logs --since "$inicio" --until "$fim" esp32-estufa 2>&1)
regras=$(grep -c -E "^(regra|proteção) +->" <<< "$log" || true)
medidas=$(grep -c "^medida  ->" <<< "$log" || true)
log_volta=$(docker logs -t --since "$fim" esp32-estufa 2>&1)
reconexao=$(grep "Conectada" <<< "$log_volta" | head -1 | cut -d" " -f1 || true)
if [ -n "$reconexao" ]; then
  religou="em $(py -c "import sys,datetime as d; t=d.datetime.fromisoformat(sys.argv[1][:26]+'+00:00').timestamp(); print(f'{t-float(sys.argv[2]):.1f}')" "$reconexao" "$volta" 2>/dev/null || python3 -c "import sys,datetime as d; t=d.datetime.fromisoformat(sys.argv[1][:26]+'+00:00').timestamp(); print(f'{t-float(sys.argv[2]):.1f}')" "$reconexao" "$volta") s depois de o broker voltar"
else
  religou="NÃO reconectou em 20 s"
fi

curl -s -X POST localhost:3003/api/modo -H 'Content-Type: application/json' -H "X-Controle-Senha: $SENHA" \
  -d '{"modo":"normal"}' > /dev/null

{
  echo "E6 · autonomia sem o broker ($(date -u +%F))"
  echo "queda: $inicio a $fim (${QUEDA} s reais, ${FATOR}x = $(( QUEDA * FATOR * 24 / 1200 )) h simuladas aprox.)"
  echo "medidas feitas pela ESP32 durante a queda: $medidas"
  echo "ações da regra local durante a queda: $regras"
  grep -E "^(regra|proteção) +->" <<< "$log" | sed 's/^/  /' || true
  echo "TimeInstant no Orion: logo depois de parar $antes · no fim da queda $durante · 20 s depois $depois"
  if [ "$antes" = "$durante" ]; then echo "  o Orion ficou parado durante a queda (esperado)"; fi
  if [ "$durante" != "$depois" ]; then echo "  o Orion voltou a receber medidas"; else echo "  o Orion NÃO voltou a receber"; fi
  echo "a ESP32 reconectou $religou"
} | tee "$SAIDA"
