Write-Host "PoyrazAI GLM-4-9B Model Kurulumu Basliyor..." -ForegroundColor Cyan
Write-Host "Bu islem model boyutuna (~5.5 GB) bagli olarak vakit alabilir."

# Çalışma dizinini scriptin bulunduğu dizine ayarla
$scriptPath = Split-Path -Parent $MyInvocation.MyCommand.Definition
Set-Location -Path $scriptPath

$url = "https://huggingface.co/bartowski/glm-4-9b-chat-GGUF/resolve/main/glm-4-9b-chat-Q4_K_M.gguf"
$outPath = "models\glm-4-9b-chat-Q4_K_M.gguf"

if (!(Test-Path $outPath)) {
    Write-Host "Model indiriliyor (GLM-4-9B Q4_K_M)..." -ForegroundColor Yellow
    Invoke-WebRequest -Uri $url -OutFile $outPath
    Write-Host "Indirme tamamlandi!" -ForegroundColor Green
} else {
    Write-Host "Model dosyasi zaten mevcut, indirme atlandi." -ForegroundColor Green
}

Write-Host "Ollama servisinin acik oldugundan emin olun..." -ForegroundColor Yellow
cd models
ollama create glm4 -f Modelfile.glm4
cd ..

Write-Host "Kurulum tamamlandi! 'ollama run glm4' ile test edebilirsiniz." -ForegroundColor Green
pause
