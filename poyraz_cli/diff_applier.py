"""
PoyrazAI Diff Applier
Modele tüm dosyayı baştan yazdırmak yerine sadece SEARCH/REPLACE bloklarını ayrıştırıp
dosyalara yüksek hız ve kesinlikle uygular.
"""

import re
from pathlib import Path
from typing import List, Tuple, Dict, Any


class DiffBlock:
    def __init__(self, filename: str, search_text: str, replace_text: str):
        self.filename = filename
        self.search_text = search_text
        self.replace_text = replace_text


class DiffApplier:
    """SEARCH/REPLACE bloklarını tespit edip uygulayan motor."""

    # Dosya yolu + SEARCH/REPLACE kalıbı
    BLOCK_PATTERN = re.compile(
        r"(?:(?:^|\n)(?:###?\s*)?([^\n`:]+\.[a-zA-Z0-9_]+)\s*\n)?(?:```[a-zA-Z0-9_]*\s*\n)?"
        r"<<<<<<< SEARCH\n"
        r"(.*?)\n?"
        r"=======\n"
        r"(.*?)\n?"
        r">>>>>>> REPLACE",
        re.DOTALL,
    )

    @classmethod
    def parse_blocks(cls, response_text: str, default_file: str = "") -> List[DiffBlock]:
        """Model çıktısından tüm SEARCH/REPLACE bloklarını ayıklar."""
        blocks = []
        # Alternatif basit ayrıştırıcı
        raw_parts = response_text.split("<<<<<<< SEARCH")

        for part in raw_parts[1:]:
            if "=======" not in part or ">>>>>>> REPLACE" not in part:
                continue

            search_part, rest = part.split("=======", 1)
            replace_part, _ = rest.split(">>>>>>> REPLACE", 1)

            search_clean = search_part.strip("\r\n")
            replace_clean = replace_part.strip("\r\n")

            # Dosya adını bir önceki metnin son satırından tahmin et
            filename = default_file
            blocks.append(DiffBlock(filename=filename, search_text=search_clean, replace_text=replace_clean))

        return blocks

    @classmethod
    def apply_to_file(cls, filepath: Path, search_text: str, replace_text: str) -> Tuple[bool, str]:
        """Belirtilen dosyaya SEARCH/REPLACE değişikliğini uygular."""
        if not filepath.exists():
            # Dosya yoksa ve search_text boşsa yeni dosya oluştur
            if not search_text.strip():
                filepath.parent.mkdir(parents=True, exist_ok=True)
                filepath.write_text(replace_text + "\n", encoding="utf-8")
                return True, f"Yeni dosya oluşturuldu: {filepath.name}"
            return False, f"HATA: Dosya bulunamadı: {filepath}"

        content = filepath.read_text(encoding="utf-8", errors="replace")

        # 1. Birebir eşleşme dene
        if search_text in content:
            new_content = content.replace(search_text, replace_text, 1)
            filepath.write_text(new_content, encoding="utf-8")
            return True, f"Değişiklik uygulandı: {filepath.name}"

        # 2. Satır sonu (CRLF / LF) normalize ederek dene
        normalized_content = content.replace("\r\n", "\n")
        normalized_search = search_text.replace("\r\n", "\n")
        normalized_replace = replace_text.replace("\r\n", "\n")

        if normalized_search in normalized_content:
            new_content = normalized_content.replace(normalized_search, normalized_replace, 1)
            filepath.write_text(new_content, encoding="utf-8")
            return True, f"Değişiklik (normalize edilerek) uygulandı: {filepath.name}"

        # 3. Boşluk toleranslı satır satır eşleme
        search_lines = [s.strip() for s in normalized_search.splitlines() if s.strip()]
        content_lines = normalized_content.splitlines()

        match_start = -1
        for i in range(len(content_lines) - len(search_lines) + 1):
            window = [c.strip() for c in content_lines[i : i + len(search_lines)]]
            if window == search_lines:
                match_start = i
                break

        if match_start != -1:
            before = content_lines[:match_start]
            after = content_lines[match_start + len(search_lines) :]
            new_content = "\n".join(before + [normalized_replace] + after) + "\n"
            filepath.write_text(new_content, encoding="utf-8")
            return True, f"Değişiklik (boşluk toleranslı) uygulandı: {filepath.name}"

        return False, f"HATA: SEARCH bloku {filepath.name} içinde bulunamadı."
