#!/usr/bin/env bash
# =================================================================================
#  PEL220 - Estufa: modo da simulação. A mesma ESP32 simulada, N vezes mais rápida,
#  para mostrar tudo acontecendo em poucos minutos (dia e noite, ventilador, aspersão,
#  lâmpadas, nebulização e a caixa d'água). A física não muda: só o relógio anda mais
#  depressa. É o mesmo que o seletor "Modo da simulação" das páginas 3D e SVG.
#
#      bash estufa/demo.sh            Demonstração: 8x, um dia simulado em 150 s; o solo
#                                     começa em 31 %, então a aspersão liga logo
#      bash estufa/demo.sh 4          o mesmo, 4x (qualquer número de 1 a 20)
#      bash estufa/demo.sh caixa      Caixa baixa: 8x com a caixa em 40 L; a bomba fica
#                                     bloqueada (não roda a seco) até a boia chegar a 150 L
#      bash estufa/demo.sh tudo       Tudo narrado, para apresentar ou gravar: um dia inteiro
#                                     (4x, ~6 min); uma faixa no alto da página 3D/SVG conta
#                                     cada acionamento, o motivo e quem agiu (ESP32 ou gêmeo)
#      bash estufa/demo.sh tudo 3     o mesmo, 3x (mais devagar, mais tempo para ler)
#      bash estufa/demo.sh normal     volta ao tempo normal (um dia em 20 min)
#
#  Sem recriar contêineres: o servidor da página (estufa-3d, POST /api/modo) pede o modo à
#  ESP32 simulada pela porta de controle interna e recomeça o gêmeo do zero. O histórico
#  fica. O bash estufa/subir.sh também volta ao tempo normal.
# =================================================================================
set -e
cd "$(dirname "$0")/../fiware"

MODO="${1:-demo}"
FATOR=""
case "$MODO" in
  normal|caixa) ;;
  demo|tudo) FATOR="${2:-}" ;;
  *[!0-9.]*|"") echo "uso: bash estufa/demo.sh [fator de 1 a 20 | caixa | tudo [fator] | normal]"; exit 1 ;;
  *) FATOR="$MODO"; MODO=demo ;;
esac
if [ -n "$FATOR" ]; then
  case "$FATOR" in *[!0-9.]*) echo "o fator deve ser um número de 1 a 20"; exit 1 ;; esac
  awk -v f="$FATOR" 'BEGIN { exit !(f >= 1 && f <= 20) }' || { echo "o fator deve ficar entre 1 e 20"; exit 1; }
fi

# a pilha em dia (só recria o que mudou): a ESP32 com o controle, o gêmeo e a página
docker compose up -d --build esp32-estufa gemeo estufa-3d >/dev/null 2>&1 || docker compose up -d --build esp32-estufa gemeo estufa-3d

SENHA=$(grep -E '^ESTUFA_SENHA_CONTROLE=' .env 2>/dev/null | cut -d= -f2- | tr -d '\r')   # só vale com PUBLICAR_EM
CORPO="{\"modo\": \"$MODO\"${FATOR:+, \"fator\": $FATOR}}"
for tentativa in 1 2 3 4 5 6 7 8 9 10; do        # o estufa-3d pode estar subindo
  RESPOSTA=$(curl -s -X POST localhost:3003/api/modo -H 'Content-Type: application/json' -H "X-Controle-Senha: $SENHA" \
    -d "$CORPO" -w '\n%{http_code}' || true)
  [ "$(echo "$RESPOSTA" | tail -n 1)" = 200 ] && break
  sleep 2
done
if [ "$(echo "$RESPOSTA" | tail -n 1)" != 200 ]; then
  echo "Não consegui trocar o modo: $(echo "$RESPOSTA" | head -n 1)"
  exit 1
fi
F=$(echo "$RESPOSTA" | head -n 1 | sed -n 's/.*"aceleracao": *\([0-9.]*\).*/\1/p')
F="${F:-1}"

case "$MODO" in
  normal) echo "== Tempo normal: um dia simulado em 20 min, uma medida a cada 5 s" ;;
  demo)   echo "== Demonstração: ${F}x mais rápido, solo começando em 31 %" ;;
  caixa)  echo "== Caixa baixa: ${F}x mais rápido, caixa em 40 L e solo em 31 %" ;;
  tudo)   echo "== Tudo narrado: um dia inteiro, ${F}x mais rápido (começa às 2 h, caixa em 40 L, solo em 31 %)" ;;
esac
echo "   (a ESP32 simulada e o gêmeo recomeçaram do zero; o histórico no MySQL fica)"
echo

if [ "$MODO" = tudo ]; then
  awk -v f="$F" 'BEGIN {
    printf "Abra (ou recarregue) http://localhost:3003 ou /svg e comece a gravar. A faixa no alto conta cada\n"
    printf "acionamento, o motivo e quem agiu:\n"
    printf "  - agora: a introdução, com a ESP32 muda; ela liga em 20 s, às 2 h da manhã simuladas;\n"
    printf "  - a caixa com 40 L deixa a bomba bloqueada até a boia chegar a 150 L (~%.0f s);\n", 2520 / (72 * f)
    printf "  - o sol nasce ~%.0f s depois; lâmpadas, aspersão (o gêmeo antecipa), ventilador e névoa vêm ao longo do dia;\n", 4 * 3600 / (72 * f)
    printf "  - o dia simulado dura %.0f s; no nascer do sol seguinte (~%.0f s depois da partida) vem o resumo do dia.\n", 1200 / f, 28 * 3600 / (72 * f)
  }'
elif [ "$MODO" != normal ]; then
  # tempos do modelo (um dia = 1200 s no tempo normal; irrigação a cada ~2,4 dias, durando ~24 min simulados = 4 medidas)
  awk -v f="$F" 'BEGIN {
    printf "O que acontece, mais ou menos (um dia simulado = %.0f s):\n", 1200 / f
    printf "  - aspersão: logo no começo (o solo está em 31 %%), depois a cada ~%.0f s; cada irrigação\n", 2880 / f
    printf "    leva ~430 L da caixa (ela cai para ~140 L e a boia enche de novo) e dura só ~%.1f s na tela;\n", 20 / f
    printf "  - dia e noite: a cena clareia e escurece a cada %.0f s;\n", 1200 / f
    printf "  - lâmpadas: acendem no começo e no fim do dia, quando o sol está fraco;\n"
    printf "  - ventilador: liga a 24 °C perto do meio-dia e desliga a 22 °C no fim da tarde;\n"
    printf "  - nebulização: liga com o ar seco (VPD alto) e desliga quando ele umedece;\n"
    printf "  - gêmeo digital (quadro no canto da cena e http://localhost:3004/estado): prevê 1 h à frente\n"
    printf "    e liga ventilador, névoa e aspersão ANTES da regra local (veja a \"última decisão\").\n"
  }'
  # a boia repõe 3 L/min (18 L por medida): de 40 a 150 L são 7 medidas = 42 min simulados
  [ "$MODO" = caixa ] && awk -v f="$F" 'BEGIN { printf "  - caixa: abaixo de 100 L a bomba fica bloqueada; a boia repõe 3 L/min e a libera em 150 L\n    (~%.0f s); a aspersão esvazia a caixa de novo e o ciclo se repete enquanto o solo pede água.\n", 2520 / (72 * f) }'
fi
echo
[ "$MODO" = normal ] || echo "Para voltar ao normal: bash estufa/demo.sh normal (ou o botão Normal na página)"
if [ -n "${CODESPACE_NAME:-}" ]; then
  DOMINIO="${GITHUB_CODESPACES_PORT_FORWARDING_DOMAIN:-app.github.dev}"
  echo "Estufa em 3D: https://${CODESPACE_NAME}-3003.${DOMINIO}   ·   Painel: https://${CODESPACE_NAME}-3002.${DOMINIO}"
else
  echo "Estufa em 3D: http://localhost:3003   ·   Versão leve: http://localhost:3003/svg   ·   Painel: http://localhost:3002   ·   Gêmeo: http://localhost:3004/estado"
fi
