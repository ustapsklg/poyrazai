#!/usr/bin/env pwsh
# PoyrazAI - Custom Model Olusturma Scripti
Write-Host "PoyrazAI custom modeli olusturuluyor..." -ForegroundColor Cyan

$modelfile = Join-Path $PSScriptRoot "..\models\Modelfile.poyrazai"
$ollamaBin = "$env:LOCALAPPDATA\Programs\Ollama\ollama.exe"

if (Test-Path $modelfile) {
    & $ollamaBin create poyrazai -f $modelfile
    Write-Host "`nModel basariyla olusturuldu!" -ForegroundColor Green
    & $ollamaBin list
} else {
    Write-Host "HATA: $modelfile bulunamadi!" -ForegroundColor Red
}
