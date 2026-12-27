@echo off
title PoyrazAI - Durduruluyor...

echo =======================================================
echo          POYRAZAI SISTEMI DURDURULUYOR...
echo =======================================================
echo.

:: 1. Open-WebUI Container Durdur
echo [1/2] Open-WebUI container durduruluyor...
powershell -NoProfile -ExecutionPolicy Bypass -Command "docker stop open-webui 2>$null | Out-Null"
echo       Open-WebUI durduruldu.

:: 2. Ollama Kapat
echo.
echo [2/2] Ollama servisi kapatiliyor...
powershell -NoProfile -ExecutionPolicy Bypass -Command "Stop-Process -Name '*ollama*' -Force -ErrorAction SilentlyContinue"
echo       Ollama kapatildi (RAM/VRAM temizlendi).

echo.
echo =======================================================
echo   TUM SERVISLER DURDURULDU!
echo =======================================================
echo.
echo Bu pencere 4 saniye icinde otomatik kapanacak...
ping 127.0.0.1 -n 4 >nul
