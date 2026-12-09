#!/bin/sh
# PEL220 - Estufa: prepara as senhas e o certificado do broker a cada partida e sobe o Mosquitto.
# As senhas vêm do fiware/.env (estufa/seguranca/criar_env.py), que fica FORA do git (risco R3).
# O certificado vem do volume fiware_mqtt-tls (estufa/certificados/gerar.sh, risco R2).
# No repositório não há senha, hash nem chave: só este script, as ACLs e o mosquitto.conf.
set -e
CONF=/mosquitto/config
umask 077

# --- 8883: os usuários da estufa ------------------------------------------------------
ARQ=$CONF/senhas
: > "$ARQ"
for par in "iotagent:$MQTT_SENHA_IOTA" "estufa001:$MQTT_SENHA_ESP32" \
           "monitor:$MQTT_SENHA_MONITOR" "teste:$MQTT_SENHA_TESTE"; do
  usuario=${par%%:*}
  senha=${par#*:}
  if [ -z "$senha" ]; then
    echo "Falta a senha de $usuario: crie o fiware/.env com python3 estufa/seguranca/criar_env.py" >&2
    exit 1
  fi
  mosquitto_passwd -b "$ARQ" "$usuario" "$senha"     # hash PBKDF2-SHA512
done

# --- 1883: nenhum usuário (só o anônimo da Base); quem manda usuário e senha é recusado ---
: > "$CONF/senhas-1883"

# --- o certificado do broker (gerado pelo serviço "certificados") ----------------------
for arq in ca.crt servidor.crt servidor.key; do
  if [ ! -s "/tls/$arq" ]; then
    echo "Falta /tls/$arq: suba pelo docker compose (o serviço certificados roda antes) ou pelo bash estufa/subir.sh" >&2
    exit 1
  fi
done
mkdir -p "$CONF/tls"
cp /tls/ca.crt /tls/servidor.crt /tls/servidor.key "$CONF/tls/"

chown -R mosquitto:mosquitto "$ARQ" "$CONF/senhas-1883" "$CONF/tls"
echo "senhas do broker geradas para 4 usuários (hash PBKDF2); TLS na 8883 com o certificado de $(date -r /tls/servidor.crt +%F)"
exec /docker-entrypoint.sh /usr/sbin/mosquitto -c "$CONF/mosquitto.conf"
