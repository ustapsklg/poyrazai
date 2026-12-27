#!/usr/bin/env python3
"""
PoyrazAI RAG Kod Indeksleyici
Proje dosyalarini ChromaDB'ye vektör olarak indeksler.
Embedding: Ollama nomic-embed-text (lokal, gizli)
Kullanim: python rag/indexer.py [proje_klasoru]
"""

import sys
import os
import hashlib
import json
import argparse
from pathlib import Path
from datetime import datetime

# ChromaDB importu
try:
    import chromadb
    from chromadb.config import Settings
except ImportError:
    print("HATA: chromadb kurulu degil. Calistir: pip install chromadb")
    sys.exit(1)

# Ollama HTTP API ile embedding
try:
    import requests
except ImportError:
    print("HATA: requests kurulu degil. Calistir: pip install requests")
    sys.exit(1)


# ── Ayarlar ────────────────────────────────────────────────
OLLAMA_URL      = os.getenv("POYRAZAI_BASE_URL", "http://localhost:11434")
EMBED_MODEL     = os.getenv("POYRAZAI_EMBED_MODEL", "nomic-embed-text")  # Ollama'da calisacak embed modeli
DB_PATH         = Path(__file__).parent / "chroma_db"
HASH_CACHE_PATH = Path(__file__).parent / "file_hashes.json"

# Indekslenecek uzantilar
CODE_EXTENSIONS = {
    ".py", ".js", ".ts", ".jsx", ".tsx",
    ".cpp", ".c", ".h", ".hpp",
    ".java", ".cs", ".go", ".rs",
    ".html", ".css", ".json", ".yaml", ".yml",
    ".md", ".txt", ".sh", ".bat", ".ps1",
}

# Atlanan klasorler
SKIP_DIRS = {
    "__pycache__", ".git", "node_modules", ".venv", "venv",
    "dist", "build", ".idea", ".vscode", "chroma_db",
    "open-webui-data", ".gemini", "tmp", "temp",
}

MAX_FILE_SIZE_KB = 500  # Bu boyutun uzerindeki dosyalar atlanir


# ── Yardimci fonksiyonlar ───────────────────────────────────

def get_file_hash(filepath: Path) -> str:
    """Dosyanin MD5 hashini hesapla (degisim tespiti icin)."""
    try:
        with open(filepath, "rb") as f:
            return hashlib.md5(f.read()).hexdigest()
    except Exception:
        return ""


def load_hash_cache() -> dict:
    """Onceki hash cache'ini yukle."""
    if HASH_CACHE_PATH.exists():
        try:
            with open(HASH_CACHE_PATH, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return {}
    return {}


def save_hash_cache(cache: dict):
    """Hash cache'ini kaydet."""
    try:
        with open(HASH_CACHE_PATH, "w", encoding="utf-8") as f:
            json.dump(cache, f, indent=2)
    except Exception:
        pass


def get_embedding(text: str) -> list[float]:
    """Ollama uzerinden nomic-embed-text ile embedding al."""
    resp = requests.post(
        f"{OLLAMA_URL}/api/embeddings",
        json={"model": EMBED_MODEL, "prompt": text},
        timeout=30,
    )
    resp.raise_for_status()
    return resp.json()["embedding"]


def chunk_code(content: str, filepath: str, chunk_size: int = 100) -> list[dict]:
    """
    Kodu satirlara gore parcalara bol.
    Her parca icin metadata ekle (dosya, satir_baslangic, satir_bitis).
    """
    lines = content.splitlines()
    chunks = []
    for i in range(0, len(lines), chunk_size):
        chunk_lines = lines[i : i + chunk_size]
        chunk_text = "\n".join(chunk_lines)
        if chunk_text.strip():  # Bos parclari atla
            chunks.append({
                "text": chunk_text,
                "metadata": {
                    "filepath": filepath,
                    "start_line": i + 1,
                    "end_line": min(i + chunk_size, len(lines)),
                    "extension": Path(filepath).suffix,
                },
            })
    return chunks


def collect_files(project_dir: Path) -> list[Path]:
    """Projeden indekslenecek tum dosyalari topla."""
    files = []
    try:
        for fpath in project_dir.rglob("*"):
            try:
                # Klasorleri atla
                if any(skip in fpath.parts for skip in SKIP_DIRS):
                    continue
                # Sadece dosyalar
                if not fpath.is_file():
                    continue
                # Uzanti filtresi
                if fpath.suffix.lower() not in CODE_EXTENSIONS:
                    continue
                # Boyut filtresi
                if fpath.stat().st_size > MAX_FILE_SIZE_KB * 1024:
                    continue
                files.append(fpath)
            except (OSError, PermissionError):
                continue
    except Exception as e:
        print(f"UYARI: Dosya tarama sirasinda hata: {e}")
    return files


# ── Ana indeksleme fonksiyonu ───────────────────────────────

def index_project(project_dir: Path, force: bool = False):
    """
    Projeyi ChromaDB'ye indeksle.
    Sadece degisen/yeni dosyalari guncelle (incremental).
    """
    print(f"\n PoyrazAI RAG Indeksleyici")
    print(f"   Proje: {project_dir.absolute()}")
    print(f"   Veritabani: {DB_PATH}")
    print(f"   Embed modeli: {EMBED_MODEL}")
    print()

    # Ollama baglantisini kontrol et
    try:
        resp = requests.get(f"{OLLAMA_URL}/api/tags", timeout=5)
        models = [m["name"] for m in resp.json().get("models", [])]
        if not any(EMBED_MODEL in m for m in models):
            print(f"UYARI: '{EMBED_MODEL}' modeli bulunamadi.")
            print(f"Indirmek icin: ollama pull {EMBED_MODEL}")
            return
    except Exception as e:
        print(f"HATA: Ollama'ya baglanilamadi ({e})")
        print("Ollama'nin calistigindan emin olun: PoyrazAI_Baslat.bat")
        sys.exit(1)

    # ChromaDB baglantisi
    client = chromadb.PersistentClient(
        path=str(DB_PATH),
        settings=Settings(anonymized_telemetry=False),
    )
    collection = client.get_or_create_collection(
        name="poyrazai_code",
        metadata={"hnsw:space": "cosine"},
    )

    # Dosyalari topla
    files = collect_files(project_dir)
    print(f"  {len(files)} dosya bulundu.")

    # Hash cache yukle
    hash_cache = {} if force else load_hash_cache()
    new_cache = {}

    added = 0
    updated = 0
    skipped = 0

    for fpath in files:
        rel_path = str(fpath.relative_to(project_dir))
        file_hash = get_file_hash(fpath)
        if not file_hash:
            continue
        new_cache[rel_path] = file_hash

        # Degismemisse atla
        if not force and hash_cache.get(rel_path) == file_hash:
            skipped += 1
            continue

        # Dosyayi oku
        try:
            content = fpath.read_text(encoding="utf-8", errors="replace")
        except Exception:
            continue

        # Onceki parcalari sil
        try:
            existing = collection.get(where={"filepath": rel_path})
            if existing["ids"]:
                collection.delete(ids=existing["ids"])
        except Exception:
            pass

        # Parcalara bol ve indeksle
        chunks = chunk_code(content, rel_path)
        if not chunks:
            continue

        is_update = hash_cache.get(rel_path) is not None

        for j, chunk in enumerate(chunks):
            doc_id = f"{rel_path}::chunk_{j}"
            try:
                embedding = get_embedding(chunk["text"])
                collection.add(
                    ids=[doc_id],
                    embeddings=[embedding],
                    documents=[chunk["text"]],
                    metadatas=[chunk["metadata"]],
                )
            except Exception as e:
                print(f"  UYARI: {rel_path} parcasi {j} indekslenemedi: {e}")

        if is_update:
            updated += 1
            print(f"  GUNCELLENDI: {rel_path} ({len(chunks)} parca)")
        else:
            added += 1
            print(f"  EKLENDI: {rel_path} ({len(chunks)} parca)")

    # Hash cache'i kaydet
    save_hash_cache(new_cache)

    print()
    print(f" Tamamlandi!")
    print(f"   Eklendi: {added} | Guncellendi: {updated} | Atlandi: {skipped}")
    print(f"   Toplam dokuman: {collection.count()}")
    print(f"   Tarih: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="PoyrazAI RAG Kod Indeksleyici")
    parser.add_argument(
        "project_dir",
        nargs="?",
        default=".",
        help="Indekslenecek proje klasoru (varsayilan: mevcut klasor)",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Tum dosyalari yeniden indeksle (cache'i yoksay)",
    )
    args = parser.parse_args()
    index_project(Path(args.project_dir).resolve(), force=args.force)
