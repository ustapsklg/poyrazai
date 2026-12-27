"""
PoyrazAI Prompt Completer
`prompt_toolkit` ile terminalde:
  - `@dosya` yazıldığında proje dosyalarını otomatik tamamlar
  - `/komut` yazıldığında komutları listeler
"""

from pathlib import Path
from typing import Iterable, List
from prompt_toolkit.completion import CompleteEvent, Completer, Completion
from prompt_toolkit.document import Document

from poyraz_cli.repo_map import SKIP_DIRS, SUPPORTED_EXTENSIONS


class PoyrazCompleter(Completer):
    """Akıllı @dosya ve /komut tamamlayıcı."""

    COMMANDS = [
        ("/undo", "En son yapılan kod değişikliğini geri alır (Snapshot Rollback)"),
        ("/cd ", "Aktif proje çalışma dizinini değiştirir"),
        ("/rules", "Projeye özel kuralları (.poyrazrules) görüntüler/oluşturur"),
        ("/image ", "Görsel veya UI taslağını analiz edip koda döker"),
        ("/voice", "Mikrofonu açıp sesli komut dinler (Jarvis modu)"),
        ("/skill ", "Özel yetenekleri listeler veya çalıştırır (/skill run <isim>)"),
        ("/mcp", "MCP sunucularını ve araçlarını yönetir"),
        ("/map", "Projenin AST kod mimari haritasını gösterir"),
        ("/search ", "DuckDuckGo üzerinden internette araştırma yapar"),
        ("/fetch ", "Bir web sayfasının içeriğini okur ve özetler"),
        ("/model", "Kullanılan Brain ve Editor modellerini görüntüler"),
        ("/test ", "Otonom doğrulama için test komutu ayarlar (örn: /test pytest)"),
        ("/clear", "Terminal ekranını temizler"),
        ("/help", "Yardım menüsünü gösterir"),
        ("/exit", "Uygulamadan çıkar"),
    ]

    def __init__(self, project_dir: Path):
        self.project_dir = Path(project_dir).resolve()

    def set_project_dir(self, new_dir: Path):
        self.project_dir = Path(new_dir).resolve()

    def get_project_files(self) -> List[str]:
        """Projedeki uygun dosyaların göreceli yollarını listeler."""
        files = []
        try:
            for fpath in self.project_dir.rglob("*"):
                try:
                    if any(skip in fpath.parts for skip in SKIP_DIRS):
                        continue
                    if fpath.is_file() and (fpath.suffix.lower() in SUPPORTED_EXTENSIONS or fpath.name.endswith(".md") or fpath.name.endswith(".json")):
                        rel_path = str(fpath.relative_to(self.project_dir)).replace("\\", "/")
                        files.append(rel_path)
                except Exception:
                    continue
        except Exception:
            pass
        return sorted(files)

    def get_completions(self, document: Document, complete_event: CompleteEvent) -> Iterable[Completion]:
        text_before_cursor = document.text_before_cursor

        # 1. Komut Tamamlama (/...)
        if text_before_cursor.startswith("/"):
            word = text_before_cursor
            for cmd, desc in self.COMMANDS:
                if cmd.startswith(word):
                    yield Completion(
                        cmd,
                        start_position=-len(word),
                        display=cmd,
                        display_meta=desc,
                    )
            return

        # 2. @dosya Tamamlama
        last_at_idx = text_before_cursor.rfind("@")
        if last_at_idx != -1:
            query = text_before_cursor[last_at_idx + 1 :]
            # Boşluk yoksa tamamlama yap
            if " " not in query:
                files = self.get_project_files()
                for fname in files:
                    if query.lower() in fname.lower():
                        yield Completion(
                            fname,
                            start_position=-len(query),
                            display=f"@{fname}",
                            display_meta="Dosya Bağlamı",
                        )
