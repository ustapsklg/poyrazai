$scriptPath = Split-Path -Parent $MyInvocation.MyCommand.Definition
Set-Location -Path $scriptPath

$url = "https://huggingface.co/bartowski/DeepSeek-R1-Distill-Qwen-14B-GGUF/resolve/main/DeepSeek-R1-Distill-Qwen-14B-Q4_K_M.gguf"
$outPath = "models\DeepSeek-R1-Distill-Qwen-14B-Q4_K_M.gguf"

Write-Host "PoyrazAI - DeepSeek-R1-Distill-Qwen-14B Kurulumu" -ForegroundColor Cyan
Write-Host "VRAM: ~9.5 GB (Q4_K_M) - RX 7800 XT icin ideal"

if (!(Test-Path $outPath)) {
    Write-Host "Model indiriliyor (~9.5 GB)..." -ForegroundColor Yellow
    Invoke-WebRequest -Uri $url -OutFile $outPath
    Write-Host "Indirme tamamlandi!" -ForegroundColor Green
} else {
    Write-Host "Model dosyasi zaten mevcut." -ForegroundColor Green
}

Set-Content -Path "models\Modelfile.deepseek-r1" -Value @'
FROM ./DeepSeek-R1-Distill-Qwen-14B-Q4_K_M.gguf
PARAMETER num_ctx 32768
PARAMETER temperature 0.0
PARAMETER repeat_penalty 1.05
PARAMETER top_p 0.95
PARAMETER num_gpu 99
PARAMETER stop <|end_of_thought|>
PARAMETER stop <|endoftext|>
'@

Write-Host "Ollama kaydediliyor..." -ForegroundColor Yellow
Set-Location models
ollama create deepseek-r1 -f Modelfile.deepseek-r1
Set-Location ..
Write-Host "Tamamlandi! Test: ollama run deepseek-r1" -ForegroundColor Green
pause
