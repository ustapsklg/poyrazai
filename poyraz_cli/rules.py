"""
PoyrazAI Project Rules Manager
Proje klasöründeki `.poyrazrules`, `POYRAZ.md` veya `.cursorrules` dosyalarını okur
ve modele projeye özel geliştirici kuralları olarak enjekte eder.
"""

from pathlib import Path
from typing import Optional


class RuleManager:
    """Proje kural dosyası yöneticisi."""

    RULE_FILES = [".poyrazrules", "POYRAZ.md", "rules.md", ".cursorrules"]

    def __init__(self, project_dir: Path):
        self.project_dir = Path(project_dir).resolve()

    def get_rules(self) -> str:
        """Mevcut kuralları okur."""
        for fname in self.RULE_FILES:
            fpath = self.project_dir / fname
            if fpath.exists():
                try:
                    content = fpath.read_text(encoding="utf-8", errors="replace").strip()
                    if content:
                        return f"\n### PROJEYE ÖZEL GELİŞTİRİCİ KURALLARI ({fname}):\n{content}\n"
                except Exception:
                    pass
        return ""

    def init_rules(self) -> Path:
        """Varsayılan bir .poyrazrules şablonu oluşturur."""
        fpath = self.project_dir / ".poyrazrules"
        if not fpath.exists():
            template = """# PoyrazAI Proje Kuralları
# Bu dosyadaki kurallar her kodlama işleminde model tarafından otomatik uygulanır.

[KODLAMA STİLİ]
- Python için: PEP 8 standartları, tip ipuçları (type hints) kullan.
- Modülerlik: Her fonksiyon tek bir amaca hizmet etsin (Single Responsibility).
- Hata Yakalama: Kritik noktalarda try-except ve anlaşılır loglar ekle.

[PROJEYE ÖZEL KISITLAMALAR]
- Türkçe açıklamalar ve İngilizce değişken/fonksiyon adları.
- Gereksiz dış kütüphane ekleme; standart kütüphaneleri tercih et.
"""
            fpath.write_text(template, encoding="utf-8")
        return fpath
