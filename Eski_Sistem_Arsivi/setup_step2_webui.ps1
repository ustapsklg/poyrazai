#!/usr/bin/env pwsh
# PoyrazAI Kurulum Scripti - Adim 2: Open-WebUI (Docker)
# Onkosul: Docker Desktop calisiyor olmali

Write-Host "========================================" -ForegroundColor Cyan
Write-Host "  PoyrazAI - Open-WebUI Kurulumu" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan

# Docker calisiyor mu?
$dockerStatus = docker ps 2>$null
if ($LASTEXITCODE -ne 0) {
    Write-Host "HATA: Docker Desktop calismıyor! Lutfen Docker Desktop'i baslatin ve tekrar deneyin." -ForegroundColor Red
    exit 1
}
Write-Host "Docker calisıyor." -ForegroundColor Green

# Eski container varsa temizle
Write-Host "`n[1/3] Eski Open-WebUI container kontrol ediliyor..." -ForegroundColor Yellow
$existingContainer = docker ps -a --filter "name=open-webui" --format "{{.Names}}" 2>$null
if ($existingContainer -eq "open-webui") {
    Write-Host "      Eski container bulundu, kaldiriliyor..." -ForegroundColor Yellow
    docker stop open-webui 2>$null | Out-Null
    docker rm open-webui 2>$null | Out-Null
    Write-Host "      Temizlendi." -ForegroundColor Green
}

# Open-WebUI image indir
Write-Host "`n[2/3] Open-WebUI image indiriliyor..." -ForegroundColor Yellow
docker pull ghcr.io/open-webui/open-webui:main
Write-Host "      Image hazir." -ForegroundColor Green

# Container baslat
# host.docker.internal: Docker icinden Windows'taki Ollama'ya erisim icin
Write-Host "`n[3/3] Open-WebUI container baslatiliyor..." -ForegroundColor Yellow

$dataPath = Join-Path $PSScriptRoot "..\open-webui-data"

docker run -d `
    -p 3000:8080 `
    -e OLLAMA_BASE_URL=http://host.docker.internal:11434 `
    -e WEBUI_SECRET_KEY=poyrazai-local-secret-2024 `
    -v "${dataPath}:/app/backend/data" `
    --name open-webui `
    --restart always `
    ghcr.io/open-webui/open-webui:main

if ($LASTEXITCODE -eq 0) {
    Write-Host "`n========================================" -ForegroundColor Cyan
    Write-Host "  Open-WebUI Baslatildi!" -ForegroundColor Green
    Write-Host "========================================" -ForegroundColor Cyan
    Write-Host "`nArayuz: http://localhost:3000" -ForegroundColor White
    Write-Host "  - Ilk acilista admin hesabi olustur" -ForegroundColor Gray
    Write-Host "  - Settings > Connections > Ollama: http://host.docker.internal:11434" -ForegroundColor Gray
    Write-Host "  - Settings > Personalization > Memory: Aktif et" -ForegroundColor Gray
    Write-Host "`nSonraki adim: setup_step3_cline.ps1 calistir" -ForegroundColor Yellow
    
    # Tarayiciyi ac
    Start-Sleep -Seconds 5
    Write-Host "`nTarayici aciliyor..." -ForegroundColor Yellow
    Start-Process "http://localhost:3000"
} else {
    Write-Host "HATA: Container baslatılamadi!" -ForegroundColor Red
    docker logs open-webui
}
