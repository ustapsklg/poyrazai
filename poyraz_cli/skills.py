"""
PoyrazAI Skill & Macro Manager
Kullanıcının özel yetenekler (skills), makrolar ve uzmanlık alanları tanımlamasını sağlar.
Örn: /skill run add-tests main.py
"""

import json
from pathlib import Path
from typing import Dict, List, Optional


class SkillManager:
    """Özel yetenekler ve iş akışları yöneticisi."""

    def __init__(self, project_dir: Path):
        self.project_dir = Path(project_dir).resolve()
        self.global_skill_dir = Path.home() / ".poyraz_skills"
        self.local_skill_dir = self.project_dir / ".poyraz_skills"
        self._init_dirs()

    def _init_dirs(self):
        self.global_skill_dir.mkdir(parents=True, exist_ok=True)
        self.local_skill_dir.mkdir(parents=True, exist_ok=True)
        self._create_builtin_skills()

    def _create_builtin_skills(self):
        """Yerleşik hazır yetenekler oluşturur."""
        builtins = {
            "add-tests": {
                "name": "add-tests",
                "description": "Verilen dosya için kapsamlı pytest birim testleri yazar.",
                "prompt": "Bu dosya için tüm sınır durumları (edge-cases) kapsayan kapsamlı pytest birim testleri (unit tests) yaz. Test dosyası `test_<dosya>.py` olmalı.",
            },
            "refactor-clean": {
                "name": "refactor-clean",
                "description": "Kodu temiz kod (Clean Code) ve SOLID prensiplerine göre refactor eder.",
                "prompt": "Bu dosyadaki kodu Clean Code prensiplerine göre refactor et. Fonksiyonları sadeleştir, karmaşıklığı azalt ve tip ipuçları ekle.",
            },
            "docstring": {
                "name": "docstring",
                "description": "Tüm fonksiyon ve sınıflara açıklayıcı docstring ve açıklamalar ekler.",
                "prompt": "Bu dosyadaki her fonksiyon ve sınıfa standart formatta docstring açıklamaları ve Türkçe yorum satırları ekle.",
            },
            "game-ui": {
                "name": "game-ui",
                "description": "Pygame / CustomTkinter / Web için modern Game UI bileşenleri tasarlar.",
                "prompt": "Modern, şık, duyarlı ve oyun temalı bir UI arayüzü tasarla ve kodla. Renk paleti karanlık ve fütüristik olsun.",
            },
            "arduino-pinout": {
                "name": "arduino-pinout",
                "description": "Arduino donanım ve sensör kodları için hatasız C++ pin optimizasyonu yapar.",
                "prompt": "Arduino/C++ kodunu donanım optimizasyonlu olarak yaz. Kesmeler (Interrupts), debounce mantığı ve pin koruması ekle.",
            },
        }
        for skill_name, data in builtins.items():
            fpath = self.global_skill_dir / f"{skill_name}.json"
            if not fpath.exists():
                with open(fpath, "w", encoding="utf-8") as f:
                    json.dump(data, f, indent=2, ensure_ascii=False)

    def list_skills(self) -> List[Dict]:
        """Kullanılabilir tüm yetenekleri listeler."""
        skills = []
        for sdir in [self.global_skill_dir, self.local_skill_dir]:
            for fpath in sdir.glob("*.json"):
                try:
                    with open(fpath, "r", encoding="utf-8") as f:
                        skills.append(json.load(f))
                except Exception:
                    pass
        return skills

    def get_skill(self, name: str) -> Optional[Dict]:
        """İsme göre yetenek bulur."""
        for sdir in [self.local_skill_dir, self.global_skill_dir]:
            fpath = sdir / f"{name}.json"
            if fpath.exists():
                try:
                    with open(fpath, "r", encoding="utf-8") as f:
                        return json.load(f)
                except Exception:
                    pass
        return None

    def add_skill(self, name: str, description: str, prompt: str, local: bool = False) -> Path:
        """Yeni bir yetenek kaydeder."""
        target_dir = self.local_skill_dir if local else self.global_skill_dir
        fpath = target_dir / f"{name}.json"
        data = {
            "name": name,
            "description": description,
            "prompt": prompt,
        }
        with open(fpath, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        return fpath
