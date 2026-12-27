#!/usr/bin/env pwsh
# PoyrazAI Kurulum Scripti - Adim 3: Cline (VS Code Extension) + MCP
# Onkosul: VS Code kurulu olmali

Write-Host "========================================" -ForegroundColor Cyan
Write-Host "  PoyrazAI - Cline + MCP Kurulumu" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan

# VS Code var mi?
$codeCheck = code --version 2>$null
if ($LASTEXITCODE -ne 0) {
    Write-Host "HATA: VS Code bulunamadi. https://code.visualstudio.com adresinden indir." -ForegroundColor Red
    exit 1
}
Write-Host "VS Code bulundu: $($codeCheck[0])" -ForegroundColor Green

# Node.js var mi? (MCP filesystem server icin gerekli)
$nodeCheck = node --version 2>$null
if ($LASTEXITCODE -ne 0) {
    Write-Host "`n[!] Node.js bulunamadi. MCP filesystem server icin gerekli." -ForegroundColor Yellow
    Write-Host "    https://nodejs.org adresinden LTS versiyonu indir ve kur, sonra bu scripti tekrar calistir." -ForegroundColor Yellow
} else {
    Write-Host "Node.js: $nodeCheck" -ForegroundColor Green
}

# Python/uv var mi? (MCP git server icin gerekli)
$uvCheck = uvx --version 2>$null
if ($LASTEXITCODE -ne 0) {
    Write-Host "[!] uv bulunamadi. MCP git server icin gerekli." -ForegroundColor Yellow
    Write-Host "    Yuklemek icin: pip install uv  veya  winget install astral-sh.uv" -ForegroundColor Gray
} else {
    Write-Host "uv: $uvCheck" -ForegroundColor Green
}

# ---- Cline extension yukle ----
Write-Host "`n[1/3] Cline extension yukleniyor..." -ForegroundColor Yellow
code --install-extension saoudrizwan.claude-dev --force
if ($LASTEXITCODE -eq 0) {
    Write-Host "      Cline yuklendi!" -ForegroundColor Green
} else {
    Write-Host "      Cline yuklenemedi - VS Code Marketplace'den manuel yukle: 'Cline'" -ForegroundColor Red
}

# ---- Cline MCP ayarlarini kopyala ----
Write-Host "`n[2/3] MCP ayarlari konfigure ediliyor..." -ForegroundColor Yellow
$clineSettingsDir = "$env:APPDATA\Code\User\globalStorage\saoudrizwan.claude-dev\settings"
$mcpSource = Join-Path $PSScriptRoot "..\mcp\cline_mcp_settings.json"

if (-not (Test-Path $clineSettingsDir)) {
    New-Item -ItemType Directory -Force -Path $clineSettingsDir | Out-Null
}

if (Test-Path $mcpSource) {
    Copy-Item $mcpSource "$clineSettingsDir\cline_mcp_settings.json" -Force
    Write-Host "      MCP ayarlari kopyalandi: $clineSettingsDir" -ForegroundColor Green
}

# ---- Cline API ayarlari ---
# Cline icin Ollama baglantisinın nasil yapilacagi gostermek icin bir rehber dosya olustur
Write-Host "`n[3/3] Cline konfigurasyonu rehberi olusturuluyor..." -ForegroundColor Yellow

$clineGuide = @"
# Cline'i PoyrazAI ile Baglamak

## VS Code'da Cline Panelini Ac
1. Sol sidebar'da Cline ikonuna tikla (robot ikonu)
2. Dis disli (Settings) ikonuna tikla

## API Ayarlari
- API Provider: Ollama
- Base URL: http://localhost:11434
- Model: poyrazai (veya qwen2.5-coder:14b)

## MCP Ayarlari Dogrulama
- Cline panelinde ust kisimda "MCP Servers" ikonuna tikla
- "filesystem" ve "git" server'larinin listede gorundugunu dogrula
- Yeşil indicator = calisıyor

## Ilk Test
Cline'a soyle: "Masaustunde LocalAI klasorundeki dosyaları listele"
Cline MCP araciyla dosyalari okuyabiliyorsa kurulum tamamdir.
"@

$clineGuide | Out-File (Join-Path $PSScriptRoot "..\CLINE_SETUP.txt") -Encoding UTF8

Write-Host "========================================" -ForegroundColor Cyan
Write-Host "  Adim 3 Tamamlandi!" -ForegroundColor Green
Write-Host "========================================" -ForegroundColor Cyan
Write-Host "`nYapilacaklar:" -ForegroundColor White
Write-Host "  1. VS Code'u yeniden baslat" -ForegroundColor Gray
Write-Host "  2. Cline panelinde Ollama'yi secin" -ForegroundColor Gray
Write-Host "  3. Model olarak 'poyrazai' secin" -ForegroundColor Gray
Write-Host "  4. CLINE_SETUP.txt dosyasini oku" -ForegroundColor Gray
Write-Host "`nDetayli rehber: CLINE_SETUP.txt (proje kokunde)" -ForegroundColor Yellow
