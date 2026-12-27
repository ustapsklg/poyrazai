"""
PoyrazAI LLM Client
Ollama ve vLLM (OpenAI-uyumlu) yerel sunucuları ile akıcı (streaming) iletişim sağlar.
Düşünce etiketlerini (<think>...</think>) ve kod yanıtlarını canlı ayrıştırır.
"""

import json
import os
from typing import Callable, Generator, List, Dict, Any, Optional
import requests


class LLMClient:
    """Ollama ve vLLM API istemcisi."""

    def __init__(self, base_url: str | None = None, backend: str | None = None):
        if base_url is None:
            base_url = os.getenv("POYRAZAI_BASE_URL", "http://localhost:11434")
        if backend is None:
            backend = os.getenv("POYRAZAI_BACKEND", "ollama")
        self.base_url = base_url.rstrip("/")
        self.backend = backend

    def is_available(self) -> bool:
        """Sunucunun ayakta olup olmadığını kontrol eder."""
        try:
            if self.backend == "ollama":
                r = requests.get(f"{self.base_url}/api/tags", timeout=3)
            else:
                r = requests.get(f"{self.base_url}/v1/models", timeout=3)
            return r.status_code == 200
        except Exception:
            return False

    def list_models(self) -> List[str]:
        """Kullanılabilir yerel modelleri listeler."""
        try:
            if self.backend == "ollama":
                r = requests.get(f"{self.base_url}/api/tags", timeout=4)
                return [m["name"] for m in r.json().get("models", [])]
            else:
                r = requests.get(f"{self.base_url}/v1/models", timeout=4)
                return [m["id"] for m in r.json().get("data", [])]
        except Exception:
            return []

    def stream_chat(
        self,
        model: str,
        messages: List[Dict[str, str]],
        temperature: float = 0.1,
        num_ctx: int = 32768,
        on_token: Optional[Callable[[str], None]] = None,
    ) -> str:
        """Modele mesaj gönderir ve yanıtı akıcı (streaming) olarak toplar."""
        full_response = []

        if self.backend == "ollama":
            payload = {
                "model": model,
                "messages": messages,
                "stream": True,
                "options": {
                    "temperature": temperature,
                    "num_ctx": num_ctx,
                    "num_gpu": 99,
                },
            }
            try:
                with requests.post(
                    f"{self.base_url}/api/chat",
                    json=payload,
                    stream=True,
                    timeout=180,
                ) as resp:
                    resp.raise_for_status()
                    for line in resp.iter_lines():
                        if line:
                            data = json.loads(line.decode("utf-8"))
                            token = data.get("message", {}).get("content", "")
                            if token:
                                full_response.append(token)
                                if on_token:
                                    on_token(token)
            except Exception as e:
                err_msg = f"\n[LLM Bağlantı Hatası: {e}]"
                full_response.append(err_msg)
                if on_token:
                    on_token(err_msg)

        else:
            # vLLM / OpenAI Compatible Endpoint
            payload = {
                "model": model,
                "messages": messages,
                "stream": True,
                "temperature": temperature,
                "max_tokens": 4096,
            }
            try:
                with requests.post(
                    f"{self.base_url}/v1/chat/completions",
                    json=payload,
                    stream=True,
                    timeout=180,
                ) as resp:
                    resp.raise_for_status()
                    for line in resp.iter_lines():
                        line_str = line.decode("utf-8").strip()
                        if line_str.startswith("data: ") and line_str != "data: [DONE]":
                            data = json.loads(line_str[6:])
                            token = data["choices"][0]["delta"].get("content", "")
                            if token:
                                full_response.append(token)
                                if on_token:
                                    on_token(token)
            except Exception as e:
                err_msg = f"\n[vLLM Bağlantı Hatası: {e}]"
                full_response.append(err_msg)
                if on_token:
                    on_token(err_msg)

        return "".join(full_response)
