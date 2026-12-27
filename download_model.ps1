[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$Host.UI.RawUI.WindowTitle = "PoyrazAI - Qwen3 Coder Model Downloader (RX 7800 XT)"

Clear-Host
Write-Host "======================================================================" -ForegroundColor Cyan
Write-Host "   PoyrazAI Qwen3 Coder Model Indirici (GGUF / Hugging Face)" -ForegroundColor Green
Write-Host "   Hedef Donanim: AMD Radeon RX 7800 XT (16 GB VRAM)" -ForegroundColor Yellow
Write-Host "======================================================================" -ForegroundColor Cyan
Write-Host ""
Write-Host "Lutfen indirmek istediginiz modeli secin:" -ForegroundColor White
Write-Host ""
Write-Host " [1] Qwen3-Coder-30B-A3B i1-IQ3_M (13.51 GB) [TAM SENIN ISTEDIGIN - IMATRIX EN IYI]" -ForegroundColor Green
Write-Host " [2] Qwen3-Coder-30B-A3B i1-IQ3_S (13.29 GB) [IMATRIX - EKSTRA KV BOSLUGU]" -ForegroundColor Cyan
Write-Host " [3] Qwen3-Coder-30B-A3B Q3_K_M   (13.70 GB) [UNSLOTH STANDART]" -ForegroundColor Yellow
Write-Host " [4] Qwen2.5-Coder-14B   Q4_K_M   ( 9.00 GB) [HAFIF ALTERNATIF]" -ForegroundColor Magenta
Write-Host " [5] Ozel Hugging Face GGUF indirme linki gir" -ForegroundColor Gray
Write-Host " [6] Cikis" -ForegroundColor Gray
Write-Host ""

$choice = Read-Host "Seciminiz (1-6)"

$modelsDir = Join-Path $PSScriptRoot "models"
if (-not (Test-Path $modelsDir)) {
    New-Item -ItemType Directory -Path $modelsDir -Force | Out-Null
}

$destFile = Join-Path $modelsDir "qwen3-coder-30b-a3b.gguf"
$url = ""

switch ($choice.Trim()) {
    "1" {
        # mradermacher i1-IQ3_M (13.51 GB) -> Imatrix ile Q4 kalitesine cok yakin, 16 GB VRAM'e mukemmel oturur
        $url = "https://huggingface.co/mradermacher/Qwen3-Coder-30B-A3B-Instruct-i1-GGUF/resolve/main/Qwen3-Coder-30B-A3B-Instruct.i1-IQ3_M.gguf"
    }
    "2" {
        # mradermacher i1-IQ3_S (13.29 GB) -> Imatrix
        $url = "https://huggingface.co/mradermacher/Qwen3-Coder-30B-A3B-Instruct-i1-GGUF/resolve/main/Qwen3-Coder-30B-A3B-Instruct.i1-IQ3_S.gguf"
    }
    "3" {
        # unsloth Q3_K_M (13.70 GB)
        $url = "https://huggingface.co/unsloth/Qwen3-Coder-30B-A3B-Instruct-GGUF/resolve/main/Qwen3-Coder-30B-A3B-Instruct-Q3_K_M.gguf"
    }
    "4" {
        # Qwen2.5-Coder-14B Q4_K_M
        $url = "https://huggingface.co/Qwen/Qwen2.5-Coder-14B-Instruct-GGUF/resolve/main/qwen2.5-coder-14b-instruct-q4_k_m.gguf"
    }
    "5" {
        $url = Read-Host "Dogrudan GGUF URL'sini yapistirin"
    }
    default {
        Write-Host "Cikiliyor..." -ForegroundColor Gray
        exit 0
    }
}

if ([string]::IsNullOrWhiteSpace($url)) {
    Write-Host "Gecersiz URL!" -ForegroundColor Red
    exit 1
}

Write-Host ""
Write-Host "Indirme Baslatiliyor..." -ForegroundColor Cyan
Write-Host "URL:   $url" -ForegroundColor Gray
Write-Host "Hedef: $destFile" -ForegroundColor Green
Write-Host ""
Write-Host "Indirme suruyor, lutfen pencereyi kapatmayin..." -ForegroundColor Yellow
Write-Host ""

try {
    $curl = Get-Command curl.exe -ErrorAction SilentlyContinue
    if ($curl) {
        & curl.exe -L -k --progress-bar -o "$destFile" "$url"
    } else {
        $wc = New-Object System.Net.WebClient
        $wc.DownloadFile($url, $destFile)
    }

    if (Test-Path $destFile) {
        $sizeGB = [math]::Round((Get-Item $destFile).Length / 1GB, 2)
        Write-Host ""
        Write-Host "======================================================================" -ForegroundColor Green
        Write-Host "   Model basariyla indirildi! ($sizeGB GB)" -ForegroundColor Green
        Write-Host "   Konum: $destFile" -ForegroundColor Cyan
        Write-Host "   Simdi 'start_agent.bat' ile ajani baslatabilirsiniz." -ForegroundColor Yellow
        Write-Host "======================================================================" -ForegroundColor Green
    } else {
        Write-Host "Dosya olusturulamadi!" -ForegroundColor Red
    }
} catch {
    Write-Host "Hata olustu: $_" -ForegroundColor Red
}

Write-Host ""
Read-Host "Devam etmek icin Enter'a basin..."