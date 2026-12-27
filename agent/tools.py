"""
PoyrazAI V2 — Araç (Tool) Tanımları
Mevcut poyraz_cli/ modüllerini LangChain @tool dekoratörleriyle sarar.
Her araç Ollama function calling ile otomatik tetiklenir.
"""
import os
import subprocess
import sys
from pathlib import Path
from typing import Optional

from langchain_core.tools import tool

# Proje kök dizinini sys.path'e ekle (poyraz_cli'yi import edebilmek için)
_PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))


# ─────────────────────────────────────────────────────────────────────────────
# Dosya Sistemi Araçları
# ─────────────────────────────────────────────────────────────────────────────

@tool
def read_file(file_path: str, workspace: str = ".") -> str:
    """Belirtilen dosyayı okur ve içeriğini döner.
    Büyük dosyalarda ilk 200 satır döner.
    
    Args:
        file_path: Okunacak dosyanın yolu (workspace'e göre göreceli veya mutlak)
        workspace: Çalışma dizini (göreceli yollar için referans)
    """
    try:
        path = Path(file_path)
        if not path.is_absolute():
            path = Path(workspace) / file_path
        path = path.resolve()

        if not path.exists():
            return f"HATA: Dosya bulunamadı: {path}"
        if not path.is_file():
            return f"HATA: Bu bir dosya değil: {path}"

        content = path.read_text(encoding="utf-8", errors="replace")
        lines = content.splitlines()
        if len(lines) > 200:
            truncated = "\n".join(lines[:200])
            return f"{truncated}\n\n... (toplam {len(lines)} satır, ilk 200 gösteriliyor)"
        return content
    except Exception as e:
        return f"HATA: {e}"


@tool
def write_file(file_path: str, content: str, workspace: str = ".") -> str:
    """Belirtilen dosyayı oluşturur veya üzerine yazar.
    
    Args:
        file_path: Yazılacak dosyanın yolu (workspace'e göre göreceli veya mutlak)
        content: Dosyaya yazılacak içerik
        workspace: Çalışma dizini
    """
    try:
        path = Path(file_path)
        if not path.is_absolute():
            path = Path(workspace) / file_path
        path = path.resolve()

        # Üst dizinleri oluştur
        path.parent.mkdir(parents=True, exist_ok=True)

        # Snapshot al (geri alma için)
        try:
            from poyraz_cli.snapshot import SnapshotManager
            snap_mgr = SnapshotManager(Path(workspace))
            if path.exists():
                snap_mgr.create_snapshot([path], description=f"write_file: {path.name}")
        except Exception:
            pass  # Snapshot başarısız olsa da yazmaya devam et

        path.write_text(content, encoding="utf-8")
        return f"✔ Dosya yazıldı: {path} ({len(content.splitlines())} satır)"
    except Exception as e:
        return f"HATA: {e}"


@tool
def list_directory(dir_path: str = ".", workspace: str = ".") -> str:
    """Bir klasörün içeriğini listeler (dosya ve alt klasörler).
    
    Args:
        dir_path: Listelenecek klasörün yolu (varsayılan: workspace)
        workspace: Çalışma dizini
    """
    try:
        path = Path(dir_path)
        if not path.is_absolute():
            path = Path(workspace) / dir_path
        path = path.resolve()

        if not path.exists():
            return f"HATA: Klasör bulunamadı: {path}"
        if not path.is_dir():
            return f"HATA: Bu bir klasör değil: {path}"

        entries = []
        for item in sorted(path.iterdir()):
            if item.name.startswith("."):
                continue
            if item.is_dir():
                entries.append(f"📁 {item.name}/")
            else:
                size_kb = item.stat().st_size / 1024
                entries.append(f"📄 {item.name} ({size_kb:.1f} KB)")

        if not entries:
            return f"Klasör boş: {path}"

        return f"📂 {path}\n" + "\n".join(entries)
    except Exception as e:
        return f"HATA: {e}"


# ─────────────────────────────────────────────────────────────────────────────
# Terminal Araçları
# ─────────────────────────────────────────────────────────────────────────────

# Güvenlik: Bu komutların çalıştırılmasına izin VERİLMEZ
_BLOCKED_COMMANDS = {
    "rm", "rmdir", "del", "format", "shutdown", "reboot",
    "mkfs", "dd", "fdisk", ":(){:|:&};:", ">(){ :|: & };:"
}


@tool
def run_terminal_command(command: str, workspace: str = ".") -> str:
    """Belirtilen terminal/shell komutunu çalıştırır ve çıktısını döner.
    Tehlikeli komutlar (rm, format, shutdown vb.) engellenir.
    
    Args:
        command: Çalıştırılacak komut (örn: 'python test.py', 'pip list', 'dir')
        workspace: Komutun çalıştırılacağı dizin
    """
    # Güvenlik kontrolü
    cmd_lower = command.strip().lower()
    for blocked in _BLOCKED_COMMANDS:
        if cmd_lower.startswith(blocked) or f" {blocked} " in cmd_lower:
            return f"ENGELLENDI: '{blocked}' komutu güvenlik kısıtlaması nedeniyle çalıştırılamaz."

    try:
        work_dir = Path(workspace).resolve()
        result = subprocess.run(
            command,
            shell=True,
            cwd=str(work_dir),
            capture_output=True,
            text=True,
            timeout=60,
            encoding="utf-8",
            errors="replace",
        )
        output = result.stdout or ""
        stderr = result.stderr or ""

        response = f"$ {command}\n"
        if output:
            response += output
        if stderr:
            response += f"\n[STDERR]:\n{stderr}"
        if result.returncode != 0:
            response += f"\n[Çıkış kodu: {result.returncode}]"

        # Çok uzun çıktıları kırp
        if len(response) > 3000:
            response = response[:3000] + "\n... (çıktı kırpıldı)"

        return response
    except subprocess.TimeoutExpired:
        return f"HATA: Komut zaman aşımına uğradı (60s): {command}"
    except Exception as e:
        return f"HATA: {e}"


# ─────────────────────────────────────────────────────────────────────────────
# Bilgi & Araştırma Araçları
# ─────────────────────────────────────────────────────────────────────────────

@tool
def web_search(query: str, max_results: int = 5) -> str:
    """DuckDuckGo üzerinden web araması yapar.
    
    Args:
        query: Arama sorgusu
        max_results: Maksimum sonuç sayısı (varsayılan: 5)
    """
    try:
        from poyraz_cli.web_search import search_web
        results = search_web(query, max_results=max_results)
        if not results:
            return "Sonuç bulunamadı."
        lines = []
        for i, r in enumerate(results, 1):
            lines.append(f"{i}. **{r['title']}**")
            lines.append(f"   {r['snippet']}")
            lines.append(f"   🔗 {r['url']}")
        return "\n".join(lines)
    except Exception as e:
        return f"Web arama hatası: {e}"


@tool
def ast_repo_map(workspace: str = ".") -> str:
    """Projenin AST (Abstract Syntax Tree) haritasını çıkarır.
    Sınıf, fonksiyon ve metot imzalarını özetler.
    
    Args:
        workspace: Haritası çıkarılacak proje dizini
    """
    try:
        from poyraz_cli.repo_map import RepoMap
        rmap = RepoMap(Path(workspace))
        result = rmap.build_map()
        if not result or result.strip() == "":
            return "Proje haritası oluşturulamadı veya dizinde Python dosyası yok."
        return result
    except Exception as e:
        return f"AST harita hatası: {e}"


@tool
def undo_last_change(workspace: str = ".") -> str:
    """Son kod değişikliğini geri alır (Snapshot Rollback).
    
    Args:
        workspace: Çalışma dizini
    """
    try:
        from poyraz_cli.snapshot import SnapshotManager
        snap_mgr = SnapshotManager(Path(workspace))
        ok, msg = snap_mgr.undo()
        return f"{'✔ Geri alındı: ' if ok else '✖ '}{msg}"
    except Exception as e:
        return f"Geri alma hatası: {e}"


# ─────────────────────────────────────────────────────────────────────────────
# Görev Takibi Araçları (Claude Code TodoWrite tarzı)
# ─────────────────────────────────────────────────────────────────────────────

_TODO_FILE = ".poyraz_todo.md"


@tool
def todo_write(todos: str, workspace: str = ".") -> str:
    """Görev listesini günceller. Çok adımlı görevlerde ilerlemeyi takip eder.
    Streamlit arayüzünde görsel olarak gösterilir.

    Args:
        todos: JSON formatında görev listesi.
               Format: '[{"id":"1","content":"Görev açıklaması","status":"pending|in_progress|completed"}, ...]'
        workspace: Çalışma dizini
    """
    import json
    try:
        todo_list = json.loads(todos)
    except json.JSONDecodeError:
        return "HATA: todos parametresi geçerli JSON olmalı. Format: [{\"id\":\"1\",\"content\":\"...\",\"status\":\"pending\"}]"

    try:
        path = Path(workspace).resolve() / _TODO_FILE

        # Markdown formatında yaz
        lines = ["# 📋 PoyrazAI Görev Listesi\n"]
        status_icons = {
            "completed":  "✅",
            "in_progress": "🔄",
            "pending":    "⬜",
        }
        for todo in todo_list:
            icon = status_icons.get(todo.get("status", "pending"), "⬜")
            lines.append(f"- {icon} **[{todo.get('id', '?')}]** {todo.get('content', '')}")

        # Özet satırı
        total = len(todo_list)
        done  = sum(1 for t in todo_list if t.get("status") == "completed")
        in_p  = sum(1 for t in todo_list if t.get("status") == "in_progress")
        lines.append(f"\n---\n**İlerleme:** {done}/{total} tamamlandı"
                     + (f" | {in_p} devam ediyor" if in_p else ""))

        path.write_text("\n".join(lines), encoding="utf-8")
        return f"✔ Görev listesi güncellendi ({total} görev, {done} tamamlandı) → {path.name}"
    except Exception as e:
        return f"HATA: {e}"


@tool
def todo_read(workspace: str = ".") -> str:
    """Mevcut görev listesini okur.

    Args:
        workspace: Çalışma dizini
    """
    try:
        path = Path(workspace).resolve() / _TODO_FILE
        if not path.exists():
            return "Görev listesi yok. Çok adımlı bir görev başlatmak için todo_write kullan."
        return path.read_text(encoding="utf-8")
    except Exception as e:
        return f"HATA: {e}"


# ─────────────────────────────────────────────────────────────────────────────
# Araç Listesi (graph.py'ye aktarılır)
# ─────────────────────────────────────────────────────────────────────────────

TOOLS = [
    read_file,
    write_file,
    list_directory,
    run_terminal_command,
    web_search,
    ast_repo_map,
    undo_last_change,
    todo_write,
    todo_read,
]

# İsim -> araç fonksiyonu eşlemesi (ReAct agent için)
TOOL_MAP = {t.name: t for t in TOOLS}
