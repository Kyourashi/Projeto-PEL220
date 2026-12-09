#!/bin/sh
# PEL220 - Estufa: a CA do laboratório e o certificado do broker (risco R2, docs/modelo-ameacas.md).
#
#   ca.crt         o certificado da CA: vai para quem CONECTA (ESP32, IoT Agent, testes, MQTTX),
#                  que só aceita o broker assinado por ela (sem isso, um broker falso pegaria a senha)
#   ca.key         a chave da CA: só serve para assinar; fica no volume, nunca no repositório
#   servidor.crt   o certificado do broker, assinado pela CA, válido para "mosquitto" (a rede do
#   servidor.key   Docker) e "localhost"/127.0.0.1 (este computador)
#
# Curvas elípticas (P-256): chave e aperto de mão menores que RSA 2048, o que pesa na placa real
# (o mbedTLS da ESP32 suporta ECDHE-ECDSA). Se os arquivos já existem e o certificado do broker
# vale por mais 30 dias, nada muda: as senhas e os clientes continuam valendo.
set -e
D=/tls
cd "$D"

if [ -f ca.crt ] && [ -f servidor.crt ] && [ -f servidor.key ] \
   && openssl x509 -in servidor.crt -noout -checkend 2592000 >/dev/null; then
  echo "certificados do broker já existem e valem (até $(openssl x509 -in servidor.crt -noout -enddate | cut -d= -f2))"
  exit 0
fi

umask 077
if [ ! -f ca.key ] || [ ! -f ca.crt ]; then
  openssl ecparam -name prime256v1 -genkey -noout -out ca.key
  openssl req -x509 -new -key ca.key -sha256 -days 3650 -subj "/O=PEL220 Estufa/CN=CA do laboratorio PEL220" \
    -addext "basicConstraints=critical,CA:TRUE" -addext "keyUsage=critical,keyCertSign,cRLSign" -out ca.crt
  echo "CA nova: válida por 10 anos"
fi

openssl ecparam -name prime256v1 -genkey -noout -out servidor.key
openssl req -new -key servidor.key -subj "/O=PEL220 Estufa/CN=mosquitto" -out servidor.csr
cat > ext.cnf <<EOF
basicConstraints=CA:FALSE
keyUsage=critical,digitalSignature
extendedKeyUsage=serverAuth
subjectAltName=DNS:mosquitto,DNS:localhost,IP:127.0.0.1
EOF
openssl x509 -req -in servidor.csr -CA ca.crt -CAkey ca.key -CAcreateserial -sha256 -days 825 \
  -extfile ext.cnf -out servidor.crt
rm -f servidor.csr ext.cnf

# O certificado da CA é público (os clientes precisam lê-lo, e o IoT Agent roda sem root).
# As chaves ficam só para o dono (root); o iniciar.sh do Mosquitto copia a dele com o dono certo.
chmod 644 ca.crt servidor.crt
chmod 600 ca.key servidor.key
echo "certificado do broker novo: mosquitto, localhost e 127.0.0.1, até $(openssl x509 -in servidor.crt -noout -enddate | cut -d= -f2)"
