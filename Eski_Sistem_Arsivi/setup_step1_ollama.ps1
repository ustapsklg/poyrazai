#!/usr/bin/env pwsh
# PoyrazAI Kurulum Scripti - Adim 1: Ollama + Model Kurulumu
# Calistirmak icin: PowerShell'i Administrator olarak ac, bu scripti calistir

Write-Host "========================================" -ForegroundColor Cyan
Write-Host "  PoyrazAI - Kurulum Basladi" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan

# ---- ADIM 1: Ollama indir ve kur ----
Write-Host "`n[1/5] Ollama indiriliyor..." -ForegroundColor Yellow

$ollamaInstaller = "$env:TEMP\OllamaSetup.exe"
$ollamaUrl = "https://ollama.com/download/OllamaSetup.exe"

try {
    Invoke-WebRequest -Uri $ollamaUrl -OutFile $ollamaInstaller -UseBasicParsing
    Write-Host "      Indirme tamamlandi." -ForegroundColor Green
} catch {
    Write-Host "      HATA: Indirme basarisiz. Manuel olarak https://ollama.com/download adresinden indir." -ForegroundColor Red
    exit 1
}

Write-Host "[2/5] Ollama kuruluyor (silent install)..." -ForegroundColor Yellow
Start-Process -FilePath $ollamaInstaller -ArgumentList "/silent" -Wait
Write-Host "      Kurulum tamamlandi." -ForegroundColor Green

# PATH'i guncelle (yeni kurulum icin gerekli)
$env:PATH = [System.Environment]::GetEnvironmentVariable("PATH", "Machine") + ";" + [System.Environment]::GetEnvironmentVariable("PATH", "User")

# Ollama servisini bekle
Write-Host "[3/5] Ollama servisi bekleniyor..." -ForegroundColor Yellow
Start-Sleep -Seconds 5

# Ollama'nin calismaya basladigini dogrula
$ollamaCheck = ollama --version 2>$null
if ($LASTEXITCODE -ne 0) {
    Write-Host "      Ollama bulunamadi. Bilgisayari yeniden baslatip scriptin Adim 2'sini calistir." -ForegroundColor Red
    Write-Host "      Ollama kurulumu manuel dogrulama gerekiyor." -ForegroundColor Yellow
    exit 0
}
Write-Host "      Ollama $ollamaCheck hazir." -ForegroundColor Green

# ---- ADIM 2: Modelleri indir ----
Write-Host "`n[4/5] Qwen2.5-Coder 14B indiriliyor (~8.7GB, internet hizina gore 10-30 dakika surebilir)..." -ForegroundColor Yellow
Write-Host "      Beklerken kahve icebilirsin :)" -ForegroundColor Gray
ollama pull qwen2.5-coder:14b

Write-Host "`n      Qwen3 8B (hizli sohbet modeli) indiriliyor (~5GB)..." -ForegroundColor Yellow
ollama pull qwen3:8b

# ---- ADIM 3: Custom model olustur ----
Write-Host "`n[5/5] PoyrazAI custom modeli olusturuluyor (64k context)..." -ForegroundColor Yellow
$modelfilePath = Join-Path $PSScriptRoot "..\models\Modelfile.poyrazai"

if (Test-Path $modelfilePath) {
    ollama create poyrazai -f $modelfilePath
    Write-Host "      PoyrazAI modeli olusturuldu!" -ForegroundColor Green
} else {
    Write-Host "      Modelfile bulunamadi: $modelfilePath" -ForegroundColor Red
}

# ---- SONUC ----
Write-Host "`n========================================" -ForegroundColor Cyan
Write-Host "  Adim 1 Tamamlandi!" -ForegroundColor Green
Write-Host "========================================" -ForegroundColor Cyan
Write-Host "`nKurulu modeller:" -ForegroundColor White
ollama list

Write-Host "`nSonraki adim: setup_step2_webui.ps1 calistir" -ForegroundColor Yellow
