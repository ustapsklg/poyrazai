Write-Host "PoyrazAI - Qwen2.5-Coder-7B (Editor/Fast Model) Kurulumu" -ForegroundColor Cyan
Write-Host "Bu model Dual Model mimarisinde EDITOR katmani olarak calisacak."
Write-Host "VRAM: ~4.7 GB | Hiz: 70+ tok/s | Guc: Hizli kod yazma"
Write-Host ""

$scriptPath = Split-Path -Parent $MyInvocation.MyCommand.Definition
Set-Location -Path $scriptPath

Write-Host "Ollama'dan Qwen2.5-Coder-7B indiriliyor..." -ForegroundColor Yellow
ollama pull qwen2.5-coder:7b
Write-Host "Kurulum tamamlandi!" -ForegroundColor Green
Write-Host "Artik PoyrazAI_Terminal_Modu.bat'ta Editor modeli olarak kullanilabilir." -ForegroundColor Green
pause
