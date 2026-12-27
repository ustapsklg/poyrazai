#!/usr/bin/env python3
"""
PoyrazAI RAG + LSP Destekli Proje Baslangic Scripti
Aider'i baslatmadan once:
  1. nomic-embed-text modelinin varligini kontrol eder
  2. Projeyi RAG ile indeksler (sadece degisen dosyalar)
  3. En alakali dosyalari semantik olarak bulur
  4. Aider'i dual-model + LSP lint + diff moduyla baslatir

Kullanim: python rag/start_aider.py [--brain MODEL] [--fast MODEL] [proje_klasoru]
"""

import subprocess
import sys
import argparse
import os
from pathlib import Path

SCRIPT_DIR   = Path(__file__).parent
PROJECT_ROOT = SCRIPT_DIR.parent
OLLAMA_URL   = os.getenv("POYRAZAI_BASE_URL", "http://localhost:11434")


def check_ollama():
    """Ollama servisinin calisip calismadigini kontrol et."""
    try:
        import requests
        r = requests.get(f"{OLLAMA_URL}/api/tags", timeout=3)
        return r.status_code == 200
    except Exception:
        return False


def ensure_embed_model():
    """nomic-embed-text modelinin yuklu oldugunu kontrol et, yoksa indir."""
    try:
        import requests
        r = requests.get(f"{OLLAMA_URL}/api/tags", timeout=5)
        models = [m["name"] for m in r.json().get("models", [])]
        if not any("nomic-embed-text" in m for m in models):
            print(" nomic-embed-text modeli indiriliyor (RAG icin gerekli)...")
            subprocess.run(["ollama", "pull", "nomic-embed-text"], check=True)
            print(" nomic-embed-text hazir!")
    except Exception as e:
        print(f" UYARI: Embed modeli kontrolu basarisiz: {e}")


def run_indexer(project_dir: Path):
    """RAG indeksleyiciyi calistir."""
    print(f"\n Proje indeksleniyor: {project_dir}")
    result = subprocess.run(
        [sys.executable, str(SCRIPT_DIR / "indexer.py"), str(project_dir)],
        capture_output=False,
    )
    return result.returncode == 0


def get_rag_context_files(query: str, project_dir: Path, n: int = 5) -> list[str]:
    """RAG ile en alakali dosyalari bul."""
    try:
        result = subprocess.run(
            [sys.executable, str(SCRIPT_DIR / "search.py"), query, "-n", str(n), "--aider"],
            capture_output=True, text=True, cwd=str(project_dir),
        )
        files = result.stdout.strip().split()
        return [f.strip('"') for f in files if f.strip('"')]
    except Exception:
        return []


def launch_aider(
    project_dir: Path,
    brain_model: str,
    fast_model: str,
    extra_files: list[str] = None,
):
    """Aider'i tam konfigurasyonla baslat."""

    # LSP tabanlı lint komutları
    lint_cmds = [
        "python:python -m pyflakes {file}",
        "javascript:node --check {file}",
        "typescript:node --check {file}",
    ]

    cmd = [
        sys.executable, "-m", "aider",
        # ── Dual model mimarisi ──
        "--model",        brain_model,     # Mimar (analiz, karar)
        "--editor-model", fast_model,      # Editor (hizli kod yazma)
        # ── Diff modu (3-4x hızlı) ──
        "--edit-format",  "diff",
        "--editor-edit-format", "diff",
        # ── Repo Map / AST ──
        "--map-tokens",   "2048",
        # ── Otonom lint / test ──
        "--auto-lint",
        "--auto-test",
        # ── Gorunum ──
        "--architect",
        "--dark-mode",
        "--show-diffs",
    ]

    # Lint komutlarini ekle
    for lc in lint_cmds:
        cmd += ["--lint-cmd", lc]

    # RAG ile bulunan ekstra dosyalari context'e ekle
    if extra_files:
        for f in extra_files[:5]:  # Max 5 dosya
            full = project_dir / f
            if full.exists():
                cmd += ["--read", str(full)]

    print(f"\n PoyrazAI Terminal — Dual Model Mimarisi")
    print(f"   Brain  (mimar): {brain_model}")
    print(f"   Editor (hizli): {fast_model}")
    print(f"   LSP Lint: pyflakes (Python) | node --check (JS/TS)")
    if extra_files:
        print(f"   RAG Context: {len(extra_files)} dosya eklendi")
    print()

    subprocess.run(cmd, cwd=str(project_dir))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="PoyrazAI RAG + Dual Model Aider Launcher")
    parser.add_argument(
        "project_dir", nargs="?", default=".",
        help="Proje klasoru (varsayilan: mevcut klasor)"
    )
    parser.add_argument(
        "--brain", default="ollama/poyrazai:latest",
        help="Mimar model (varsayilan: ollama/poyrazai:latest)"
    )
    parser.add_argument(
        "--fast", default="ollama/qwen2.5-coder:7b",
        help="Editor model (varsayilan: ollama/qwen2.5-coder:7b)"
    )
    parser.add_argument(
        "--rag-query", default="",
        help="RAG icin baslangic sorgusu (context dosyasi bulmak icin)"
    )
    parser.add_argument(
        "--skip-index", action="store_true",
        help="RAG indekslemeyi atla"
    )
    args = parser.parse_args()

    project_dir = Path(args.project_dir).resolve()

    # 1. Ollama kontrolü
    if not check_ollama():
        print("HATA: Ollama calismıyor! PoyrazAI_Baslat.bat ile baslatin.")
        sys.exit(1)

    # 2. Embed model kontrolü
    ensure_embed_model()

    # 3. Projeyi indeksle
    if not args.skip_index:
        run_indexer(project_dir)

    # 4. RAG context dosyalari
    rag_files = []
    if args.rag_query:
        rag_files = get_rag_context_files(args.rag_query, project_dir)
        if rag_files:
            print(f"\n RAG {len(rag_files)} alakali dosya buldu: {rag_files}")

    # 5. Aider'i baslat
    launch_aider(
        project_dir=project_dir,
        brain_model=args.brain,
        fast_model=args.fast,
        extra_files=rag_files,
    )
