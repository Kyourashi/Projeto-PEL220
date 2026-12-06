@echo off
rem PEL220 - Estufa: dois cliques para subir tudo no Windows (so precisa do Docker Desktop aberto)
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0subir.ps1"
pause
