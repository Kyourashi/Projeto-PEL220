#!/usr/bin/env bash
# PEL220 - Estufa: testa as defesas contra as ameaças de docs/modelo-ameacas.md.
#     bash estufa/seguranca/testar.sh
# 1. Broker e gêmeo (A1-A7, C1-C3): roda na rede do Docker, com a imagem da ESP32 (que já tem o
#    paho-mqtt) e as senhas do fiware/.env.
# 2. Portas (A8, A9, C4): roda aqui, no computador que publica as portas.
set -e -o pipefail
AQUI="$(cd "$(dirname "$0")" && pwd)"
RAIZ="$(cd "$AQUI/../.." && pwd)"
export MSYS_NO_PATHCONV=1             # Git Bash no Windows: não converter /seguranca em C:/...
[ -f "$RAIZ/fiware/.env" ] || { echo "Falta o fiware/.env (senhas do broker): rode bash estufa/subir.sh"; exit 1; }
ENVF="$RAIZ/fiware/.env"
command -v cygpath >/dev/null && ENVF="$(cygpath -w "$ENVF")"   # Git Bash: o docker.exe quer o caminho do Windows
SAIDA="$(mktemp)"
trap 'rm -f "$SAIDA"' EXIT

docker run --rm --network fiware_default -e PYTHONUNBUFFERED=1 -e RESUMO=0 --env-file "$ENVF" \
  -v "$AQUI:/seguranca:ro" --entrypoint python pel220/esp32-estufa:1.0 /seguranca/testar_seguranca.py \
  | tee "$SAIDA" || true
n=$(grep -cE '^(PASSOU|FALHOU)' "$SAIDA" || true)
[ "$n" -ge 10 ] || echo "FALHOU  --  o teste do broker e do gêmeo não rodou até o fim ($n de 10 linhas)" | tee -a "$SAIDA"

registrar() {   # código, ameaça, esperado, obtido, ok (0 = passou)
  if [ "$5" = 0 ]; then r=PASSOU; else r=FALHOU; fi
  echo "$r  $1  $2: esperado $3, obtido $4" | tee -a "$SAIDA"
}
enderecos() {   # os IPs do computador em que o contêiner publica cada porta
  docker inspect -f '{{range $p, $b := .NetworkSettings.Ports}}{{range $b}}{{$p}} em {{.HostIp}}; {{end}}{{end}}' "$@" 2>/dev/null | tr '\n' ' ' | sed 's/; *$//'
}
so_local() {    # 0 se TODAS as portas publicadas pelos contêineres estão só no 127.0.0.1
  local e; e="$(enderecos "$@")"
  [ -n "$e" ] || return 1
  ! echo "$e" | tr ';' '\n' | sed '/^ *$/d' | grep -qv " em 127\.0\.0\.1$"
}

# A8: o Orion e o IoT Agent não têm login: publicados só no 127.0.0.1, outra máquina da rede não chega
ok=0; so_local fiware-orion fiware-iot-agent || ok=1
registrar A8 "Orion (1026) e IoT Agent (4041), sem login, abertos para a rede" "só em 127.0.0.1" \
  "$(enderecos fiware-orion fiware-iot-agent)" $ok
# A9: os bancos e o Cygnus também não têm login de verdade (root/123 é a senha da Base)
ok=0; so_local db-mongo db-mysql fiware-cygnus || ok=1
registrar A9 "MongoDB, MySQL e Cygnus abertos para a rede" "só em 127.0.0.1" \
  "$(enderecos db-mongo db-mysql fiware-cygnus)" $ok
# C4: este computador continua usando o Orion (configurar.py, Postman, experimentos)
if curl -sf --max-time 5 http://localhost:1026/version >/dev/null; then ok=0; obtido="respondeu"; else ok=1; obtido="sem resposta"; fi
registrar C4 "o Orion continua atendendo este computador" "GET localhost:1026/version responde" "$obtido" $ok

passou=$(grep -c '^PASSOU' "$SAIDA" || true)
total=$(grep -cE '^(PASSOU|FALHOU)' "$SAIDA" || true)
echo
echo "$passou de $total testes passaram"
[ "$passou" = "$total" ]
