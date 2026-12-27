[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$Host.UI.RawUI.WindowTitle = "PoyrazAI - Local Coding Agent (RX 7800 XT)"

Clear-Host
Write-Host "======================================================================" -ForegroundColor Cyan
Write-Host "   POYRAZAI LOCAL CODING AGENT (Cursor-Like Pair Programmer)" -ForegroundColor Green
Write-Host "   Hardware: AMD Radeon RX 7800 XT (16 GB) + Ryzen 5 7600" -ForegroundColor Yellow
Write-Host "   Harness:  Pi (earendil-works) + Custom Tool Extensions" -ForegroundColor Magenta
Write-Host "   Engine:   llama.cpp (Vulkan/ROCm) OpenAI-Compatible Server" -ForegroundColor Cyan
Write-Host "   Search:   Tree-sitter AST + ripgrep + SQLite FTS5 (Port 8765)" -ForegroundColor White
Write-Host "======================================================================" -ForegroundColor Cyan
Write-Host ""

$workspace = $PSScriptRoot

# 1. Port Temizligi (8765)
Write-Host "[1/4] Port kontrolleri yapiliyor..." -ForegroundColor Gray
$conn = Get-NetTCPConnection -LocalPort 8765 -ErrorAction SilentlyContinue
if ($conn) {
    foreach ($c in $conn) {
        Stop-Process -Id $c.OwningProcess -Force -ErrorAction SilentlyContinue
    }
}

# 2. Code Intelligence Microservice'i baslat
Write-Host "[2/4] Code Intelligence Microservice (Port 8765) baslatiliyor..." -ForegroundColor Gray
Start-Process -FilePath "python" -ArgumentList "-m code_intel.server" -WorkingDirectory $workspace -WindowStyle Hidden

Start-Sleep -Seconds 2

try {
    $resp = Invoke-RestMethod -Uri "http://127.0.0.1:8765/health" -TimeoutSec 3 -ErrorAction Stop
    if ($resp.status -eq "ok") {
        Write-Host "      [OK] Code Intelligence API aktif: http://127.0.0.1:8765" -ForegroundColor Green
    }
} catch {
    Write-Host "      [!] Code Intelligence API baslatilamadi veya gecikti." -ForegroundColor Yellow
}

# 3. Model ve Inference Sunucusu Kontrolu
Write-Host ""
Write-Host "[3/4] Model ve Inference Sunucusu kontrol ediliyor..." -ForegroundColor Gray

$llamaRunning = $false
try {
    $m = Invoke-RestMethod -Uri "http://127.0.0.1:8080/v1/models" -TimeoutSec 2 -ErrorAction Stop
    $llamaRunning = $true
    Write-Host "      [OK] llama.cpp sunucusu zaten calisiyor (Port 8080)." -ForegroundColor Green
} catch {
    $llamaRunning = $false
}

if (-not $llamaRunning) {
    # Model dosyasi ara
    $modelFile = ""
    $primary = Join-Path $workspace "models\qwen3-coder-30b-a3b.gguf"
    if (Test-Path $primary) {
        $modelFile = $primary
    } else {
        $ggufs = Get-ChildItem -Path (Join-Path $workspace "models") -Filter "*.gguf" -ErrorAction SilentlyContinue
        if ($ggufs.Count -gt 0) {
            $modelFile = $ggufs[0].FullName
        }
    }

    if ($modelFile -and (Test-Path $modelFile)) {
        Write-Host "      Model bulundu: $(Split-Path $modelFile -Leaf)" -ForegroundColor Cyan
        Write-Host "      llama-server (Vulkan / RX 7800 XT) baslatiliyor..." -ForegroundColor Cyan

        $vulkanServer = Join-Path $workspace "llama_cpp\vulkan\llama-server.exe"
        $argsList = "-m `"$modelFile`" --port 8080 -c 16384 -ngl 99 -fa --host 127.0.0.1"
        Start-Process -FilePath $vulkanServer -ArgumentList $argsList -WindowStyle Minimized

        Write-Host "      Sunucunun ayaga kalkmasi bekleniyor (4 sn)..." -ForegroundColor Yellow
        Start-Sleep -Seconds 4
    } else {
        Write-Host "      [i] models klasorunde GGUF model bulunamadi." -ForegroundColor Yellow
        Write-Host "      Ollama sunucusu kontrol ediliyor (Port 11434)..." -ForegroundColor Yellow
        try {
            Invoke-RestMethod -Uri "http://127.0.0.1:11434/api/tags" -TimeoutSec 2 -ErrorAction Stop | Out-Null
            Write-Host "      [OK] Ollama sunucusu aktif." -ForegroundColor Green
        } catch {
            Write-Host "      Ollama arka planda baslatiliyor..." -ForegroundColor Gray
            Start-Process "ollama" -ArgumentList "serve" -WindowStyle Hidden -ErrorAction SilentlyContinue
            Start-Sleep -Seconds 3
        }
    }
}

# 4. Pi Coding Agent'i Baslat
Write-Host ""
Write-Host "[4/4] Pi Coding Agent baslatiliyor..." -ForegroundColor Cyan
Write-Host "======================================================================" -ForegroundColor Cyan
Write-Host "  Ipuclari:" -ForegroundColor White
Write-Host "  - Dosya aramak icin:         search_code ""query""" -ForegroundColor Gray
Write-Host "  - Kod agaci gormek icin:     ast_map" -ForegroundColor Gray
Write-Host "  - Sembol bulmak icin:        find_symbol ""name""" -ForegroundColor Gray
Write-Host "  - Gorev baglami icin:        build_context ""task""" -ForegroundColor Gray
Write-Host "  - Test calistirmak icin:     run_tests" -ForegroundColor Gray
Write-Host "  - Git diff gormek icin:      git_diff" -ForegroundColor Gray
Write-Host "======================================================================" -ForegroundColor Cyan
Write-Host ""

# Pi calistir
& pi --approve

Write-Host ""
Write-Host "PoyrazAI oturumu sonlandi." -ForegroundColor Gray
Read-Host "Kapatmak icin Enter'a basin..."
