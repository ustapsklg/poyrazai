# PoyrazAI vLLM + WSL2 + ROCm Kurulum Rehberi (RX 7800 XT)

> [!WARNING]
> Bu rehber ileri düzey bir kurulum içerir. ROCm + vLLM kurulumu saatler alabilir.
> **Ollama halihazırda 40+ tok/s üretiyorsa bu kuruluma gerek yoktur.**
> Yalnızca paralel istek yükü veya prodüksiyon ortamı için geçiş düşünülmeli.

---

## Neden vLLM?

| Özellik | Ollama | vLLM |
|---|---|---|
| Kurulum kolaylığı | ⭐⭐⭐⭐⭐ | ⭐⭐ |
| Tek istek latency | İyi | Daha iyi |
| Paralel istek (batch) | Orta | Çok iyi |
| Tool calling hızı | İyi | Daha iyi |
| Windows desteği | Tam | WSL2 gerekir |
| ROCm (AMD) desteği | Vulkan/ROCm | ROCm (beta) |

---

## Ön Gereksinimler

1. **Windows 11** + WSL2 aktif
2. **AMD Adrenalin sürücü 24.x veya üstü**
3. **ROCm 6.1+** (WSL2 içinde)
4. **Docker Desktop** (opsiyonel, container olarak da çalıştırılabilir)

---

## Adım 1: WSL2 Ubuntu Kurulumu

PowerShell (Yönetici olarak):
```powershell
wsl --install -d Ubuntu-22.04
wsl --set-default-version 2
```

---

## Adım 2: WSL2 İçinde ROCm Kurulumu

WSL2 Ubuntu terminali açın:
```bash
# ROCm repo ekle
wget https://repo.radeon.com/rocm/rocm.gpg.key -O - | sudo apt-key add -
echo 'deb [arch=amd64] https://repo.radeon.com/rocm/apt/6.1 jammy main' | sudo tee /etc/apt/sources.list.d/rocm.list

sudo apt update
sudo apt install -y rocm-hip-sdk hip-runtime-amd

# Kullaniciya render grubunu ekle
sudo usermod -a -G render,video $LOGNAME

# Test
rocminfo | grep "gfx"
# Beklenen cikti: gfx1101 (RX 7800 XT)
```

---

## Adım 3: vLLM AMD Kurulumu

```bash
# Python 3.11 sanal ortam
python3.11 -m venv ~/vllm-env
source ~/vllm-env/bin/activate

# vLLM AMD/ROCm build
pip install torch torchvision --index-url https://download.pytorch.org/whl/rocm6.1
pip install vllm

# Test
python -c "import vllm; print('vLLM OK')"
```

---

## Adım 4: vLLM Sunucusunu Başlatma

```bash
source ~/vllm-env/bin/activate

# OpenAI uyumlu API sunucusu (port 8000)
# Ollama'nin modellerini kullanmak icin modeli belirt
python -m vllm.entrypoints.openai.api_server \
  --model "Qwen/Qwen2.5-Coder-14B-Instruct" \
  --tensor-parallel-size 1 \
  --max-model-len 32768 \
  --port 8000 \
  --host 0.0.0.0
```

---

## Adım 5: Cline / Aider Entegrasyonu

### Cline (VS Code):
- API Provider: `OpenAI Compatible`
- Base URL: `http://localhost:8000/v1`
- Model ID: `Qwen/Qwen2.5-Coder-14B-Instruct`
- API Key: `none` (herhangi bir değer girin)

### Aider:
```bash
python -m aider \
  --model openai/Qwen2.5-Coder-14B-Instruct \
  --openai-api-base http://localhost:8000/v1 \
  --openai-api-key none \
  --edit-format diff
```

---

## WSL2 Başlatma Scripti

`setup_vllm_wsl2.sh` dosyasını WSL2 içinde çalıştırın:
```bash
chmod +x setup_vllm_wsl2.sh
./setup_vllm_wsl2.sh
```

---

## Sorun Giderme

### `rocminfo` GPU'yu görmüyor
```bash
# HSA_OVERRIDE_GFX_VERSION ile zorla
export HSA_OVERRIDE_GFX_VERSION=11.0.1
rocminfo
```

### vLLM VRAM hatası
```bash
# GPU bellek kullanımını sınırla
--gpu-memory-utilization 0.85  # %85 kullan
--max-model-len 16384          # Context'i düşür
```

### Performans beklentileri
| Senaryo | Beklenen Hız |
|---|---|
| Tam VRAM (model sığıyorsa) | 45-60 tok/s |
| Kısmi VRAM offload | 15-25 tok/s |
| Sadece CPU | 2-5 tok/s |

---

> [!TIP]
> Ollama ile 40+ tok/s alıyorsanız, vLLM geçişi **pratik fayda sağlamaz**.
> vLLM'in asıl avantajı çok sayıda eş zamanlı istek (paralel kullanıcı) senaryosunda ortaya çıkar.
