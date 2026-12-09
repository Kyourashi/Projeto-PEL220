# PEL220 - Estufa: gera a autoridade certificadora (CA) e o certificado do broker para o MQTT com TLS.
# Roda uma vez antes do Mosquitto (docker-compose.override.yml, serviço "certificados") e grava no
# volume fiware_mqtt-tls. A chave privada nunca passa pela pasta do repositório (risco R3).
# versão fixa (atualizar de propósito, conferindo os testes)
FROM alpine:3.20.10

RUN apk add --no-cache openssl

COPY gerar.sh /gerar.sh

ENTRYPOINT ["/bin/sh", "/gerar.sh"]
