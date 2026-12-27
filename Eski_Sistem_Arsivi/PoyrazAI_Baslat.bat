@echo off
title PoyrazAI - Baslatiliyor...

echo =======================================================
echo          POYRAZAI SISTEMI BASLATILIYOR...
echo =======================================================
echo.

:: 1. Ollama Servisini Baslat
echo [1/3] Ollama servisi baslatiliyor...
powershell -NoProfile -ExecutionPolicy Bypass -Command "if (-not (Get-Process -Name '*ollama*' -ErrorAction SilentlyContinue)) { Start-Process \"$env:LOCALAPPDATA\Programs\Ollama\ollama.exe\" -ArgumentList 'serve' -WindowStyle Hidden; Start-Sleep -Seconds 3 }"
echo       Ollama calisiyor (http://localhost:11434).

:: 2. Docker & Open-WebUI Container Kontrol
echo.
echo [2/3] Docker ve Open-WebUI kontrol ediliyor...
powershell -NoProfile -ExecutionPolicy Bypass -Command "docker start open-webui 2>$null | Out-Null"
echo       Open-WebUI container hazir (http://localhost:3000).

:: 3. Tarayiciyi Ac
echo.
echo [3/3] Tarayici aciliyor...
start http://localhost:3000

echo.
echo =======================================================
echo   POYRAZAI KULLANIMA HAZIR!
echo =======================================================
echo.
echo  * Web Arayuzu: http://localhost:3000
echo  * VS Code: Cline eklentisi uzerinden kullanabilirsin.
echo.
echo Bu pencere 4 saniye icinde otomatik kapanacak...
ping 127.0.0.1 -n 4 >nul

