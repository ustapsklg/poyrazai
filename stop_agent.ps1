[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$Host.UI.RawUI.WindowTitle = "PoyrazAI - Servisleri Durdur"

Write-Host "======================================================================" -ForegroundColor Yellow
Write-Host "   PoyrazAI Servisleri Durduruluyor ve VRAM Temizleniyor..." -ForegroundColor Yellow
Write-Host "======================================================================" -ForegroundColor Yellow
Write-Host ""

# 1. llama-server kapat
Write-Host "[1/3] llama-server process'leri sonlandiriliyor..." -ForegroundColor Gray
Stop-Process -Name "llama-server", "llama-cli" -Force -ErrorAction SilentlyContinue

# 2. Port 8765 kapat (Code Intel)
Write-Host "[2/3] Code Intelligence Microservice (Port 8765) kapatiliyor..." -ForegroundColor Gray
$conn8765 = Get-NetTCPConnection -LocalPort 8765 -ErrorAction SilentlyContinue
if ($conn8765) {
    foreach ($c in $conn8765) {
        Stop-Process -Id $c.OwningProcess -Force -ErrorAction SilentlyContinue
    }
}

# 3. Port 8080 kapat
Write-Host "[3/3] Port 8080 temizleniyor..." -ForegroundColor Gray
$conn8080 = Get-NetTCPConnection -LocalPort 8080 -ErrorAction SilentlyContinue
if ($conn8080) {
    foreach ($c in $conn8080) {
        Stop-Process -Id $c.OwningProcess -Force -ErrorAction SilentlyContinue
    }
}

Write-Host ""
Write-Host "======================================================================" -ForegroundColor Green
Write-Host "   [OK] Tum servisler durduruldu. GPU VRAM serbest birakildi." -ForegroundColor Green
Write-Host "======================================================================" -ForegroundColor Green
Start-Sleep -Seconds 2
