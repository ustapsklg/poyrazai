"""
PoyrazAI Vision (Image-to-Code) Engine
Görselleri (UI taslakları, ekran görüntüleri, mimari şemalar) analiz eder
ve çalışan koda dönüştürür.
"""

import base64
import os
from pathlib import Path
from typing import Optional
import requests


class VisionEngine:
    """Multimodal Görsel Analiz ve Kod Üretici."""

    def __init__(self, base_url: str | None = None, default_vision_model: str | None = None):
        if base_url is None:
            base_url = os.getenv("POYRAZAI_BASE_URL", "http://localhost:11434")
        if default_vision_model is None:
            default_vision_model = os.getenv("POYRAZAI_VISION_MODEL", "poyrazai:latest")
        self.base_url = base_url.rstrip("/")
        self.default_vision_model = default_vision_model

    def encode_image(self, image_path: Path) -> str:
        """Görseli Base64 formatına çevirir."""
        with open(image_path, "rb") as f:
            return base64.b64encode(f.read()).decode("utf-8")

    def analyze_image(
        self,
        image_path: Path,
        prompt: str = "Bu arayüzü veya çizimi detaylı analiz et ve birebir çalışan kodunu yaz.",
        model: Optional[str] = None,
    ) -> str:
        """Görseli yerel Vision modeline gönderir."""
        if not image_path.exists():
            return f"HATA: Görsel dosyası bulunamadı: {image_path}"

        img_b64 = self.encode_image(image_path)
        vision_model = model or self.default_vision_model

        payload = {
            "model": vision_model,
            "messages": [
                {
                    "role": "user",
                    "content": f"Görsel Analiz İsteği: {prompt}",
                    "images": [img_b64],
                }
            ],
            "stream": False,
            "options": {
                "temperature": 0.1,
                "num_gpu": 99,
            },
        }

        try:
            resp = requests.post(f"{self.base_url}/api/chat", json=payload, timeout=120)
            resp.raise_for_status()
            return resp.json().get("message", {}).get("content", "Yanıt alınamadı.")
        except Exception as e:
            return f"Vision Hatası ({vision_model}): {str(e)}"
