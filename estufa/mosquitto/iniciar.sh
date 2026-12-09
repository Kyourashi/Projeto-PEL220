#!/bin/sh
# PEL220 - Estufa: gera o arquivo de senhas do broker a cada partida e sobe o Mosquitto.
# As senhas vêm do fiware/.env (estufa/seguranca/criar_env.py), que fica FORA do git (risco R3).
# No repositório não há senha nem hash: só este script, a ACL e o mosquitto.conf.
set -e
ARQ=/mosquitto/config/senhas
umask 077
: > "$ARQ"
for par in "iotagent:$MQTT_SENHA_IOTA" "estufa001:$MQTT_SENHA_ESP32" \
           "monitor:$MQTT_SENHA_MONITOR" "teste:$MQTT_SENHA_TESTE"; do
  usuario=${par%%:*}
  senha=${par#*:}
  if [ -z "$senha" ]; then
    echo "Falta a senha de $usuario: crie o fiware/.env com python3 estufa/seguranca/criar_env.py" >&2
    exit 1
  fi
  mosquitto_passwd -b "$ARQ" "$usuario" "$senha"     # hash PBKDF2-SHA512, como antes
done
chown mosquitto:mosquitto "$ARQ"
echo "senhas do broker geradas para 4 usuários (hash PBKDF2)"
exec /docker-entrypoint.sh /usr/sbin/mosquitto -c /mosquitto/config/mosquitto.conf
