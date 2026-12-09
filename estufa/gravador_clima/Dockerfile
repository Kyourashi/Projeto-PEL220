# PEL220 - Estufa: gravador do clima externo (WeatherObserved:FEI no tenant estufa)
# Só a biblioteca padrão do Python: nada a instalar.
# versão fixa: o build de hoje é o de amanhã (atualizar de propósito, conferindo os testes)
FROM python:3.12.16-slim

WORKDIR /app
COPY gravador_clima.py .

CMD ["python", "-u", "gravador_clima.py"]
