# PEL220 - Gêmeo digital da estufa: sincroniza (Kalman), prevê, detecta anomalias e comanda pelo Orion.
# Só a biblioteca padrão do Python: nada a instalar.
# versão fixa: o build de hoje é o de amanhã (atualizar de propósito, conferindo os testes)
FROM python:3.12.16-slim

WORKDIR /app
COPY gemeo.py .

CMD ["python", "-u", "gemeo.py"]
