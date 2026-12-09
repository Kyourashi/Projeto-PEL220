# PEL220 - Estufa em 3D: a página (Three.js) e a ponte para o Orion.
# Só a biblioteca padrão do Python: nada a instalar.
# versão fixa: o build de hoje é o de amanhã (atualizar de propósito, conferindo os testes)
FROM python:3.12.16-slim

WORKDIR /app
COPY servidor.py .
COPY web ./web

CMD ["python", "-u", "servidor.py"]
