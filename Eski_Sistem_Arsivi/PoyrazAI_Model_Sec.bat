@echo off
title PoyrazAI Model Secimi
cls
echo =========================================
echo       POYRAZ AI MODEL SECIMI
echo =========================================
echo 1. Qwen 2.5 Coder 14B (Ana Kodlama Modeli)
echo 2. GLM-4 9B (Turkce / Genel Amacli)
echo =========================================
set /p secim="Hangi modeli baslatmak istersin? (1/2): "

if "%secim%"=="1" (
    echo Qwen 2.5 Coder 14B baslatiliyor...
    ollama run poyrazai:latest
) else if "%secim%"=="2" (
    echo GLM-4 9B baslatiliyor...
    ollama run glm4
) else (
    echo Gecersiz secim. Qwen 2.5 Coder ile baslatiliyor...
    ollama run poyrazai:latest
)
pause
