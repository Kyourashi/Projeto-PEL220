"""
PEL220 - Estufa: cria o fiware/.env com senhas aleatórias (risco R3, docs/modelo-ameacas.md): as do broker,
o token do gêmeo e as do painel (o leitor do MySQL e o admin do Grafana).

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
    "GEMEO_TOKEN": "o gêmeo só aceita /notify e /reiniciar com este token (o Orion o manda pela subscrição)",
    "MYSQL_SENHA_GRAFANA": "o usuário só de leitura do MySQL (grafana_leitor) que o painel usa",
    "GRAFANA_SENHA_ADMIN": "o admin do painel da estufa (http://localhost:3002/login)",
    "ESTUFA_SENHA_CONTROLE": "o seletor de modo e as falhas da estufa 3D, quando PUBLICAR_EM a abre para a rede",
}

texto = ENV.read_text(encoding="utf-8") if ENV.exists() else (
    "# Senhas da estufa (broker, gêmeo, painel): geradas por estufa/seguranca/criar_env.py, FORA do git.\n"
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
