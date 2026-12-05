#!/usr/bin/env bash
# =================================================================================
#  PEL220 - Estufa: modo demonstração. A mesma simulação da ESP32, N vezes mais
#  rápida, para mostrar tudo acontecendo em poucos minutos (dia e noite, ventilador,
#  aspersão, lâmpadas, nebulização e a caixa d'água). A física não muda: só o relógio
#  anda mais depressa. O solo começa quase seco (31 %), então a aspersão liga logo.
#
#      bash estufa/demo.sh            6x mais rápido: um dia simulado em 100 s
#      bash estufa/demo.sh 4          4x mais rápido (qualquer número de 1 a 20)
#      bash estufa/demo.sh caixa      6x e a caixa começando em 90 L: mostra a bomba
#                                     bloqueada (não roda a seco) e liberada pela boia
#      bash estufa/demo.sh normal     volta ao tempo normal (um dia em 10 min)
#
#  Só a ESP32 simulada é recriada; o resto da pilha continua no ar. O bash estufa/subir.sh
#  também volta ao tempo normal.
# =================================================================================
set -e
cd "$(dirname "$0")/../fiware"

MODO="${1:-6}"
CAIXA=""
SOLO=31
case "$MODO" in
  normal) FATOR=1; SOLO="" ;;
  caixa)  FATOR=6; CAIXA=90 ;;
  *[!0-9.]*|"") echo "uso: bash estufa/demo.sh [fator de 1 a 20 | caixa | normal]"; exit 1 ;;
  *)      FATOR="$MODO" ;;
esac
awk -v f="$FATOR" 'BEGIN { exit !(f >= 1 && f <= 20) }' || { echo "o fator deve ficar entre 1 e 20"; exit 1; }

if [ "$FATOR" = 1 ]; then
  echo "== Voltando ao tempo normal"
else
  echo "== Modo demonstração: ${FATOR}x mais rápido, solo começando em ${SOLO} %${CAIXA:+, caixa em ${CAIXA} L}"
fi
ACELERACAO="$FATOR" CAIXA_INICIAL="$CAIXA" SOLO_INICIAL="$SOLO" docker compose up -d --build esp32-estufa

sleep 3
echo
docker logs --tail 4 esp32-estufa
echo
if [ "$FATOR" != 1 ]; then
  # tempos do modelo (um dia = 600 s no tempo normal; irrigação a cada ~2,4 dias, durando ~24 min simulados)
  awk -v f="$FATOR" 'BEGIN {
    printf "O que acontece, mais ou menos (um dia simulado = %.0f s):\n", 600 / f
    printf "  - aspersão: logo no começo (o solo está em 31 %%), depois a cada ~%.0f s; cada irrigação\n", 1440 / f
    printf "    leva ~430 L da caixa (ela cai para ~140 L e a boia enche de novo) e dura só ~%.0f s na tela;\n", 10 / f
    printf "  - dia e noite: a cena clareia e escurece a cada %.0f s;\n", 600 / f
    printf "  - lâmpadas: acendem no começo e no fim do dia, quando o sol está fraco;\n"
    printf "  - ventilador: liga a 24 °C perto do meio-dia e desliga a 22 °C no fim da tarde;\n"
    printf "  - nebulização: liga com o ar seco (VPD alto) e desliga quando ele umedece.\n"
  }'
  # a boia repõe 3 L/min: de 90 a 150 L são 20 min simulados = 1200 / (144 × fator) s de verdade
  [ -n "$CAIXA" ] && awk -v f="$FATOR" 'BEGIN { printf "  - caixa: abaixo de 100 L a bomba fica bloqueada; a boia repõe 3 L/min e a libera em 150 L\n    (~%.1f s); a aspersão esvazia a caixa de novo e o ciclo se repete enquanto o solo pede água.\n", 1200 / (144 * f) }'
  echo
  echo "Para voltar ao normal: bash estufa/demo.sh normal"
fi
if [ -n "${CODESPACE_NAME:-}" ]; then
  DOMINIO="${GITHUB_CODESPACES_PORT_FORWARDING_DOMAIN:-app.github.dev}"
  echo "Estufa em 3D: https://${CODESPACE_NAME}-3003.${DOMINIO}   ·   Painel: https://${CODESPACE_NAME}-3002.${DOMINIO}"
else
  echo "Estufa em 3D: http://localhost:3003   ·   Versão leve: http://localhost:3003/svg   ·   Painel: http://localhost:3002"
fi
