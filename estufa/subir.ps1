# =================================================================================
#  PEL220 - Estufa: sobe (ou atualiza) a estufa inteira no Windows, só com o Docker.
#  Faz o mesmo que o subir.sh, sem precisar de Git, bash nem Python:
#  se o Python não estiver instalado, o configurar.py roda num contêiner Python.
#
#      dois cliques em estufa\subir.bat
#      (ou: powershell -ExecutionPolicy Bypass -File estufa\subir.ps1)
#
#  Para no primeiro erro e mostra onde foi.
# =================================================================================
param([switch]$SemPython)                          # -SemPython: usa o contêiner mesmo com Python instalado
$ErrorActionPreference = 'Continue'               # os erros vêm do código de saída de cada comando
$env:PYTHONUTF8 = '1'
[Console]::OutputEncoding = [Text.Encoding]::UTF8
$estufa = $PSScriptRoot
$raiz = Split-Path $estufa -Parent
Set-Location (Join-Path $raiz 'fiware')

function Rodar {                                    # roda um comando e para se ele falhar
    param([string]$Passo, [scriptblock]$Comando)
    & $Comando
    if ($LASTEXITCODE -ne 0) { throw "falhou: $Passo" }
}

try {
    docker info *> $null
    if ($LASTEXITCODE -ne 0) { throw 'o Docker não está rodando. Abra o Docker Desktop, espere ele ficar pronto e rode de novo.' }

    # Python 3.8+ instalado? (o python do Windows pode ser só um atalho da Microsoft Store)
    $py = $null
    foreach ($c in $(if ($SemPython) { @() } else { 'python', 'py', 'python3' })) {
        if (Get-Command $c -ErrorAction SilentlyContinue) {
            & $c -c 'import sys; sys.exit(0 if sys.version_info >= (3, 8) else 1)' *> $null
            if ($LASTEXITCODE -eq 0) { $py = $c; break }
        }
    }

    # Senhas (broker, gêmeo, painel) no fiware\.env, fora do git (o mesmo que estufa/seguranca/criar_env.py faz, sem Python)
    Write-Host '== 0/5 Senhas (broker, gêmeo, painel) no fiware\.env (as que existem não mudam)'
    $envArq = Join-Path $raiz 'fiware\.env'
    $texto = if (Test-Path $envArq) { [IO.File]::ReadAllText($envArq) } else {
        "# Senhas da estufa (broker, gêmeo, painel): geradas pelo subir.ps1 (ou criar_env.py), FORA do git.`n" }
    $gerador = [Security.Cryptography.RandomNumberGenerator]::Create()
    foreach ($nome in 'MQTT_SENHA_IOTA', 'MQTT_SENHA_ESP32', 'MQTT_SENHA_MONITOR', 'MQTT_SENHA_TESTE',
                      'GEMEO_TOKEN', 'MYSQL_SENHA_GRAFANA', 'GRAFANA_SENHA_ADMIN', 'ESTUFA_SENHA_CONTROLE') {
        if ($texto -notmatch "(?m)^$nome=") {
            $bytes = New-Object byte[] 18; $gerador.GetBytes($bytes)
            $senha = [Convert]::ToBase64String($bytes).Replace('+', '-').Replace('/', '_')
            $texto += "$nome=$senha`n"
            Write-Host "   senha nova: $nome"
        }
    }
    [IO.File]::WriteAllText($envArq, $texto, (New-Object Text.UTF8Encoding $false))
    # No Compose, uma variável do terminal vence o .env: aqui o .env manda (senão os testes quebram)
    foreach ($linha in ($texto -split "`n")) {
        if ($linha -match '^([A-Z_][A-Z0-9_]*)=') {
            $nome = $Matches[1]
            if (Test-Path "env:$nome") { Write-Host "   aviso: $nome estava no terminal; vale a do fiware\.env"; Remove-Item "env:$nome" }
        }
    }

    Write-Host '== 1/5 Parando a ESP32 e o gravador do clima (voltam depois do cadastro)'
    Rodar 'parar a ESP32' { docker compose stop esp32-estufa gravador-clima }

    Write-Host '== 2/5 Orion, IoT Agent e Cygnus (na primeira vez baixa as imagens: alguns minutos)'
    Rodar 'subir o Mosquitto' { docker compose up -d --wait mosquitto }
    Rodar 'subir o Orion' { docker compose up -d --wait orion }
    Rodar 'subir o IoT Agent' { docker compose up -d --wait iot-agent }
    Rodar 'subir o Cygnus' { docker compose up -d --wait cygnus }

    Write-Host '== 3/5 Estufa, cadastro da ESP32 e subscrições'
    if ($py) {
        Rodar 'configurar.py' { & $py (Join-Path $estufa 'configurar.py') }
    } else {
        Write-Host '   (Python não encontrado: o configurar.py roda num contêiner python:3.12.16-alpine)'
        # na rede do Docker: o Orion e o IoT Agent só aceitam este computador (127.0.0.1), não o host.docker.internal
        $proj = if ($env:COMPOSE_PROJECT_NAME) { $env:COMPOSE_PROJECT_NAME } else { 'fiware' }   # prefixo da rede do Compose
        Rodar 'configurar.py' { docker run --rm --network "${proj}_default" `
            -e ORION=http://orion:1026 -e IOTA=http://iot-agent:4041 -e CYGNUS_API=http://cygnus:5080 `
            -e PYTHONUTF8=1 -v "${raiz}:/repo" -w /repo python:3.12.16-alpine python estufa/configurar.py }
    }

    Write-Host '== 4/5 ESP32, gravador do clima, gêmeo digital, painel e estufa em 3D'
    # --wait: cada um só passa quando o healthcheck dele responde (no lugar de esperar um tempo fixo)
    Rodar 'subir a ESP32' { docker compose up -d --wait --build esp32-estufa }
    Rodar 'subir o gravador do clima' { docker compose up -d --build gravador-clima }
    Rodar 'subir o gêmeo' { docker compose up -d --wait --build gemeo }
    Rodar 'subir o Grafana' { docker compose up -d --wait grafana-estufa }
    Rodar 'recarregar o painel' { docker compose restart grafana-estufa }
    Rodar 'subir a estufa 3D' { docker compose up -d --wait --build estufa-3d }
    Rodar 'esperar o painel' { docker compose up -d --wait grafana-estufa }

    Write-Host '== 5/5 Conferência'
    docker compose ps --format 'table {{.Name}}\t{{.Status}}'
    Write-Host ''
    Write-Host 'Última medida da ESP32:'
    docker logs --tail 1 esp32-estufa
    Write-Host ''
    Write-Host 'Painel:          http://localhost:3002'
    Write-Host 'Estufa em 3D:    http://localhost:3003'
    Write-Host 'Versão leve:     http://localhost:3003/svg'
    Write-Host 'Gêmeo digital:   http://localhost:3004/estado'
    Start-Process 'http://localhost:3003/'
} catch {
    Write-Host ''
    Write-Host "ERRO: $($_.Exception.Message)" -ForegroundColor Red
    exit 1
}
