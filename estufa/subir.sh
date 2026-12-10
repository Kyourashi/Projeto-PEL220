#!/usr/bin/env bash
# =================================================================================
#  PEL220 - Estufa: sobe (ou atualiza) a estufa inteira, na ordem certa.
#  Pode rodar sempre: com a pilha no ar, parada, ou depois que o Codespace desligou.
#
#      bash estufa/subir.sh
#
#  Para no primeiro erro e mostra onde foi.
# =================================================================================
set -e
export PYTHONUTF8=1   # Windows: Python em UTF-8 (sem isso o configurar.py quebra ao imprimir no Git Bash)
cd "$(dirname "$0")/../fiware"
BUILD="--build"
# Python: python3 no Linux e no WSL; no Windows (Git Bash) costuma ser python ou py.
# O python3 do Windows pode ser só um atalho da Microsoft Store, por isso testa se roda de verdade.
PY=""
for c in python3 python py; do
  if command -v "$c" >/dev/null 2>&1 && "$c" -c "import sys; sys.exit(0 if sys.version_info >= (3, 8) else 1)" >/dev/null 2>&1; then
    PY="$c"; break
  fi
done
[ -n "$PY" ] || { echo "Python 3 não encontrado. Instale em https://www.python.org/downloads/"; exit 1; }
[ "${SEM_BUILD:-}" = 1 ] && BUILD="--no-build"     # só para testes sem acesso ao PyPI

echo "== 0/5 Senhas (broker, gêmeo, painel) no fiware/.env (fora do git; as que existem não mudam)"
$PY ../estufa/seguranca/criar_env.py
# No Compose, uma variável exportada no terminal vence o .env (e até o --env-file). Uma senha velha
# exportada subiria a pilha com ela, e os testes, que leem o .env, quebrariam. Aqui o .env manda.
for nome in $(grep -oE '^[A-Z_][A-Z0-9_]*=' .env | tr -d '='); do
  if [ -n "${!nome+x}" ]; then echo "   aviso: $nome estava no terminal; vale a do fiware/.env"; unset "$nome"; fi
done

echo "== 1/5 Parando a ESP32 e o gravador do clima (voltam depois do cadastro)"
docker compose stop esp32-estufa gravador-clima

echo "== 2/5 Mosquitto, Orion, IoT Agent e Cygnus"
docker compose up -d --wait mosquitto            # broker com TLS, senha e ACL (o certificado é criado antes, na 1ª vez)
docker compose up -d --wait orion
docker compose up -d --wait iot-agent
docker compose up -d --wait cygnus

echo "== 3/5 Estufa, cadastro da ESP32 e subscrições"
$PY ../estufa/configurar.py

echo "== 4/5 ESP32, gravador do clima, gêmeo digital, painel e estufa em 3D"
# --wait: cada um só passa quando o healthcheck dele responde (no lugar de esperar um tempo fixo)
docker compose up -d --wait $BUILD esp32-estufa
docker compose up -d $BUILD gravador-clima       # sem --wait: o healthcheck dele só fica verde depois da 1ª gravação
docker compose up -d --wait --build gemeo        # gêmeo digital: só biblioteca padrão
docker compose up -d --wait grafana-estufa       # antes, o mysql-leitor cria o usuário só de leitura do painel
docker compose restart grafana-estufa            # carrega o painel do arquivo
docker compose up -d --wait --build estufa-3d    # só biblioteca padrão: o build não precisa do PyPI
docker compose up -d --wait grafana-estufa       # (de novo, só para esperar o restart)

echo "== 5/5 Conferência"
docker compose ps --format "table {{.Name}}\t{{.Status}}"
echo
echo "Última medida da ESP32:"
docker logs --tail 1 esp32-estufa
echo "Última leitura do clima:"
docker logs --tail 1 gravador-clima
echo "Gêmeo digital:"
docker logs --tail 2 gemeo
echo
if [ -n "${CODESPACE_NAME:-}" ]; then
  DOMINIO="${GITHUB_CODESPACES_PORT_FORWARDING_DOMAIN:-app.github.dev}"
  echo "Painel:          https://${CODESPACE_NAME}-3002.${DOMINIO}"
  echo "Estufa em 3D:    https://${CODESPACE_NAME}-3003.${DOMINIO}"
  echo "Versão leve:     https://${CODESPACE_NAME}-3003.${DOMINIO}/svg"
  echo "Gêmeo digital:   https://${CODESPACE_NAME}-3004.${DOMINIO}/estado"
  echo "Se um link der 404: aba PORTAS → Adicionar Porta → digite a porta (3002 ou 3003) → Enter."
else
  echo "Painel:          http://localhost:3002"
  echo "Estufa em 3D:    http://localhost:3003"
  echo "Versão leve:     http://localhost:3003/svg"
  echo "Gêmeo digital:   http://localhost:3004/estado"
fi
