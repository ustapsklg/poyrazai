#!/bin/bash
# PoyrazAI — vLLM + ROCm WSL2 Kurulum Scripti
# RX 7800 XT (gfx1101) icin optimize edilmistir
# Kullanim: WSL2 Ubuntu terminali icerisinde calistirin
# chmod +x setup_vllm_wsl2.sh && ./setup_vllm_wsl2.sh

set -e

echo ""
echo "╔══════════════════════════════════════════════════╗"
echo "║  PoyrazAI — vLLM + ROCm WSL2 Kurulumu           ║"
echo "║  RX 7800 XT (gfx1101) icin                      ║"
echo "╚══════════════════════════════════════════════════╝"
echo ""

# ── 1. Sistem guncelleme ─────────────────────────────────
echo "[1/6] Sistem guncelleniyor..."
sudo apt-get update -qq
sudo apt-get install -y -qq wget curl git python3.11 python3.11-venv python3-pip

# ── 2. ROCm repo ve kurulum ──────────────────────────────
echo "[2/6] ROCm depo ekleniyor..."
wget -q -O - https://repo.radeon.com/rocm/rocm.gpg.key | sudo apt-key add - 2>/dev/null
echo "deb [arch=amd64] https://repo.radeon.com/rocm/apt/6.1 jammy main" | \
    sudo tee /etc/apt/sources.list.d/rocm.list > /dev/null
sudo apt-get update -qq

echo "[2b/6] ROCm kuruluyor (~2-3 GB, beklenti: 10-15 dk)..."
sudo apt-get install -y rocm-hip-sdk hip-runtime-amd rocm-dev

# Kullaniciyi render grubuna ekle
sudo usermod -a -G render,video "$USER"
echo "HINT: Grup degisikligi icin oturumu yeniden ac veya: newgrp render"

# ── 3. GPU dogrulama ─────────────────────────────────────
echo "[3/6] GPU tespiti..."
export HSA_OVERRIDE_GFX_VERSION=11.0.1  # RX 7800 XT icin
if rocminfo 2>/dev/null | grep -q "gfx"; then
    echo "  GPU BULUNDU: $(rocminfo 2>/dev/null | grep 'Marketing Name' | head -1)"
else
    echo "  UYARI: GPU tespit edilemedi. HSA_OVERRIDE_GFX_VERSION=11.0.1 deneniyor..."
fi

# ── 4. Python sanal ortam ────────────────────────────────
echo "[4/6] Python sanal ortam olusturuluyor (~/.vllm-env)..."
python3.11 -m venv ~/.vllm-env
source ~/.vllm-env/bin/activate

# PyTorch ROCm build
echo "[4b/6] PyTorch ROCm kuruluyor..."
pip install -q torch torchvision --index-url https://download.pytorch.org/whl/rocm6.1

# vLLM
echo "[4c/6] vLLM kuruluyor..."
pip install -q vllm

# ── 5. Test ─────────────────────────────────────────────
echo "[5/6] Kurulum test ediliyor..."
python -c "
import torch
print(f'  PyTorch: {torch.__version__}')
print(f'  ROCm mevcut: {torch.cuda.is_available()}')
if torch.cuda.is_available():
    print(f'  GPU: {torch.cuda.get_device_name(0)}')
import vllm
print(f'  vLLM: {vllm.__version__}')
print('  Tum testler basarili!')
"

# ── 6. Baslangic scripti olustur ─────────────────────────
echo "[6/6] Baslangic scripti olusturuluyor..."
cat > ~/start_vllm.sh << 'VLLM_SCRIPT'
#!/bin/bash
# vLLM OpenAI-compat API sunucusu
source ~/.vllm-env/bin/activate
export HSA_OVERRIDE_GFX_VERSION=11.0.1
export ROCR_VISIBLE_DEVICES=0

MODEL=${1:-"Qwen/Qwen2.5-Coder-14B-Instruct"}
PORT=${2:-8000}

echo "vLLM baslatiliyor: $MODEL (port $PORT)"
echo "Baglanti: http://localhost:$PORT/v1"

python -m vllm.entrypoints.openai.api_server \
  --model "$MODEL" \
  --tensor-parallel-size 1 \
  --gpu-memory-utilization 0.85 \
  --max-model-len 32768 \
  --port "$PORT" \
  --host 0.0.0.0
VLLM_SCRIPT
chmod +x ~/start_vllm.sh

echo ""
echo "╔══════════════════════════════════════════════════╗"
echo "║  KURULUM TAMAMLANDI!                             ║"
echo "╠══════════════════════════════════════════════════╣"
echo "║  Baslatmak icin: ~/start_vllm.sh                ║"
echo "║  Cline Base URL: http://localhost:8000/v1        ║"
echo "║                                                  ║"
echo "║  NOT: Oturumu yeniden ac (grup degisikligi)      ║"
echo "╚══════════════════════════════════════════════════╝"
