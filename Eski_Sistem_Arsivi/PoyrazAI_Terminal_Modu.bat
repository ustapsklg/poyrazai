@echo off
title PoyrazAI ? Dual Model + RAG + LSP (Claude Code Seviyesi)
cls
echo ================================================================
echo   POYRAZ AI - TERMINAL MODU v3 (TAM AJANSAL MIMARI)
echo ================================================================
echo.
echo  BRAIN (Mimar) Modeli ? Analiz, planlama, mimari kararlar:
echo    1. Qwen 2.5 Coder 14B (Ana kodlama modeli, 40tok/s)
echo    2. DeepSeek-R1 14B    (Reasoning + Think tags)
echo.
echo  EDITOR (Hizli) Modeli ? Kodu hizla dosyaya yazar:
echo    A. Qwen 2.5 Coder 7B  (Hizli editor - 70+ tok/s)
echo    B. GLM-4 9B           (Alternatif editor)
echo ================================================================
set /p brain="Brain modeli (1/2, Enter=1): "
set /p editor="Editor modeli (A/B, Enter=A): "

if /i "%brain%"=="2" (
    set BRAIN_MODEL=ollama/deepseek-r1
    echo Brain: DeepSeek-R1-14B
) else (
    set BRAIN_MODEL=ollama/poyrazai:latest
    echo Brain: Qwen2.5-Coder-14B
)

if /i "%editor%"=="B" (
    set EDITOR_MODEL=ollama/glm4
    echo Editor: GLM-4-9B
) else (
    set EDITOR_MODEL=ollama/qwen2.5-coder:7b
    echo Editor: Qwen2.5-Coder-7B
)

echo.
echo ================================================================
echo  RAG + LSP entegrasyon ile baslatiliyor...
echo  (Proje otomatik indekslenecek, beklenti: 10-30 sn)
echo ================================================================
echo.

REM Akilli baslatici: RAG indeksle + Dual model + LSP lint
python "%~dp0..\rag\start_aider.py" ^
  --brain %BRAIN_MODEL% ^
  --fast %EDITOR_MODEL% ^
  "%CD%"

pause
