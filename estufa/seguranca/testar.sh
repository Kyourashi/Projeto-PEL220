#!/usr/bin/env bash
# PEL220 - Estufa: testa as defesas contra as ameaças de docs/modelo-ameacas.md.
#     bash estufa/seguranca/testar.sh
# 1. Broker, gêmeo e painel (A1-A7, A10-A19, C1-C3, C5-C8): roda na rede do Docker, com a imagem da ESP32
#    (que já tem o paho-mqtt), as senhas do fiware/.env e o certificado da CA (volume fiware_mqtt-tls).
# 2. Portas (A8, A9, A20, C4): roda aqui, no computador que publica as portas.
set -e -o pipefail
AQUI="$(cd "$(dirname "$0")" && pwd)"
RAIZ="$(cd "$AQUI/../.." && pwd)"
export MSYS_NO_PATHCONV=1             # Git Bash no Windows: não converter /seguranca em C:/...
[ -f "$RAIZ/fiware/.env" ] || { echo "Falta o fiware/.env (senhas do broker): rode bash estufa/subir.sh"; exit 1; }
ENVF="$RAIZ/fiware/.env"
command -v cygpath >/dev/null && ENVF="$(cygpath -w "$ENVF")"   # Git Bash: o docker.exe quer o caminho do Windows
SAIDA="$(mktemp)"
FALSO=pel220-broker-falso             # volume temporário com o certificado do impostor (A13)
trap 'rm -f "$SAIDA"; docker volume rm -f $FALSO >/dev/null 2>&1 || true' EXIT

# O certificado do broker falso: autoassinado, com os mesmos nomes do verdadeiro, mas fora da CA do laboratório
docker run --rm -v $FALSO:/f --entrypoint sh pel220/certificados:1.0 -c \
  'cd /f && openssl req -x509 -newkey ec -pkeyopt ec_paramgen_curve:prime256v1 -nodes -days 1 \
     -subj "/O=Impostor/CN=mosquitto" -addext "subjectAltName=DNS:mosquitto,DNS:localhost,IP:127.0.0.1" \
     -keyout falso.key -out falso.crt 2>/dev/null && chmod 644 falso.key falso.crt'

PROJ="${COMPOSE_PROJECT_NAME:-fiware}"   # o prefixo da rede e dos volumes do Compose (o nome da pasta fiware/)
docker run --rm --network "${PROJ}_default" -e PYTHONUNBUFFERED=1 -e RESUMO=0 --env-file "$ENVF" \
  -v "$AQUI:/seguranca:ro" -v "${PROJ}_mqtt-tls:/tls:ro" -v $FALSO:/falso:ro \
  --entrypoint python pel220/esp32-estufa:1.0 /seguranca/testar_seguranca.py \
  | tee "$SAIDA" || true
n=$(grep -cE '^(PASSOU|FALHOU)' "$SAIDA" || true)
[ "$n" -ge 24 ] || echo "FALHOU  --  o teste do broker, do gêmeo e do painel não rodou até o fim ($n de 24 linhas)" | tee -a "$SAIDA"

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
# A20: as páginas e o gêmeo. O gêmeo (3004) sempre só aqui; o painel (3002) e a estufa 3D (3003) também,
# a menos que PUBLICAR_EM as abra de propósito para uma demonstração (aí o teste avisa)
ok=0; so_local gemeo grafana-estufa estufa-3d || ok=1
registrar A20 "gêmeo (3004), painel (3002) e estufa 3D (3003) abertos para a rede" "só em 127.0.0.1" \
  "$(enderecos gemeo grafana-estufa estufa-3d)" $ok
# C4: este computador continua usando o Orion (configurar.py, Postman, experimentos)
if curl -sf --max-time 5 http://localhost:1026/version >/dev/null; then ok=0; obtido="respondeu"; else ok=1; obtido="sem resposta"; fi
registrar C4 "o Orion continua atendendo este computador" "GET localhost:1026/version responde" "$obtido" $ok

passou=$(grep -c '^PASSOU' "$SAIDA" || true)
total=$(grep -cE '^(PASSOU|FALHOU)' "$SAIDA" || true)
echo
echo "$passou de $total testes passaram"
[ "$passou" = "$total" ]
