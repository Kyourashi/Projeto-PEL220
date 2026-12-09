"""
PEL220 - Estufa: cria o fiware/.env com senhas aleatórias para o broker (risco R3, docs/modelo-ameacas.md).

    python3 estufa/seguranca/criar_env.py

O .env fica fora do git (.gitignore). O Docker Compose o lê sozinho na pasta fiware/; o Mosquitto
gera o arquivo de senhas (hash PBKDF2) a cada partida a partir dele (estufa/mosquitto/iniciar.sh).
Se o arquivo já existe, só acrescenta as senhas que faltam: as que existem não mudam.
O subir.sh e o subir.ps1 chamam este script (o subir.ps1 faz o mesmo em PowerShell, sem Python).
"""
import pathlib
import secrets

ENV = pathlib.Path(__file__).resolve().parents[2] / "fiware" / ".env"
SENHAS = {
    "MQTT_SENHA_IOTA": "o IoT Agent (usuário iotagent): o único que publica comandos",
    "MQTT_SENHA_ESP32": "a ESP32 da estufa (usuário estufa001)",
    "MQTT_SENHA_MONITOR": "só leitura das medidas: MQTTX, testes e experimentos (usuário monitor)",
    "MQTT_SENHA_TESTE": "o teste do modelo de dados (usuário teste, chave estufateste)",
}

texto = ENV.read_text(encoding="utf-8") if ENV.exists() else (
    "# Senhas do broker MQTT da estufa: geradas por estufa/seguranca/criar_env.py, FORA do git.\n"
    "# Para trocar uma: apague a linha, rode o script de novo e suba a pilha (bash estufa/subir.sh).\n")
existentes = {linha.split("=", 1)[0].strip() for linha in texto.splitlines() if "=" in linha and not linha.lstrip().startswith("#")}
novas = [nome for nome in SENHAS if nome not in existentes]
for nome in novas:
    texto += f"# {SENHAS[nome]}\n{nome}={secrets.token_urlsafe(18)}\n"
if novas:
    ENV.write_text(texto, encoding="utf-8", newline="\n")
    print(f"fiware/.env: {len(novas)} senha(s) nova(s) ({', '.join(novas)})")
else:
    print("fiware/.env: as senhas já existem (nada mudou)")
