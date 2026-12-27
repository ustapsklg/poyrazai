#!/usr/bin/env python3
"""
PoyrazAI RAG Semantik Kod Arama
ChromaDB'de indekslenmis kodda anlamsal arama yapar.
Kullanim: python rag/search.py "database connection error handling"
"""

import os
import sys
import argparse
from pathlib import Path

# Windows console encoding fix
if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

try:
    import chromadb
    from chromadb.config import Settings
except ImportError:
    print("HATA: chromadb kurulu degil. Calistir: pip install chromadb")
    sys.exit(1)

try:
    import requests
except ImportError:
    print("HATA: requests kurulu degil.")
    sys.exit(1)


# ── Ayarlar ────────────────────────────────────────────────
OLLAMA_URL  = os.getenv("POYRAZAI_BASE_URL", "http://localhost:11434")
EMBED_MODEL = os.getenv("POYRAZAI_EMBED_MODEL", "nomic-embed-text")
DB_PATH     = Path(__file__).parent / "chroma_db"


def get_embedding(text: str) -> list[float]:
    """Ollama ile embedding al."""
    resp = requests.post(
        f"{OLLAMA_URL}/api/embeddings",
        json={"model": EMBED_MODEL, "prompt": text},
        timeout=30,
    )
    resp.raise_for_status()
    return resp.json()["embedding"]


def search(query: str, n_results: int = 5, extension_filter: str = None) -> list[dict]:
    """
    Semantik kod araması yap.
    Returns: [{ filepath, start_line, end_line, code, score }, ...]
    """
    if not DB_PATH.exists():
        print("HATA: RAG veritabani bulunamadi.")
        print("Once indeksle: python rag/indexer.py [proje_klasoru]")
        sys.exit(1)

    client = chromadb.PersistentClient(
        path=str(DB_PATH),
        settings=Settings(anonymized_telemetry=False),
    )

    try:
        collection = client.get_collection("poyrazai_code")
    except Exception:
        print("HATA: 'poyrazai_code' koleksiyonu bulunamadi. Once indexer.py calistir.")
        sys.exit(1)

    # Filtre
    where = None
    if extension_filter:
        where = {"extension": extension_filter}

    # Embedding al ve ara
    query_embedding = get_embedding(query)
    results = collection.query(
        query_embeddings=[query_embedding],
        n_results=n_results,
        where=where,
        include=["documents", "metadatas", "distances"],
    )

    output = []
    if results["documents"] and results["documents"][0]:
        for doc, meta, dist in zip(
            results["documents"][0],
            results["metadatas"][0],
            results["distances"][0],
        ):
            score = round(1 - dist, 4)  # cosine distance -> similarity
            output.append({
                "filepath":   meta.get("filepath", "?"),
                "start_line": meta.get("start_line", 0),
                "end_line":   meta.get("end_line", 0),
                "extension":  meta.get("extension", ""),
                "code":       doc,
                "score":      score,
            })

    return output


def print_results(results: list[dict], query: str):
    """Sonuclari guzel formatla."""
    print(f"\n[+] Semantik Arama: \"{query}\"")
    print(f"    {len(results)} sonuc bulundu\n")
    print("-" * 65)

    for i, r in enumerate(results, 1):
        bar = "#" * int(max(0, r["score"]) * 20)
        print(f"\n [{i}] {r['filepath']} (satir {r['start_line']}-{r['end_line']})")
        print(f"     Benzerlik: {r['score']:.2%} [{bar}]")
        print()
        # Kodu goster (max 15 satir)
        lines = r["code"].splitlines()[:15]
        for line in lines:
            print(f"     {line}")
        if len(r["code"].splitlines()) > 15:
            print(f"     ... ({len(r['code'].splitlines()) - 15} satir daha)")
        print("-" * 65)


def export_for_aider(results: list[dict]) -> str:
    """
    Aider'in --read parametresi icin dosya listesi olustur.
    En alakali dosyalari benzersiz olarak dondurur.
    """
    seen = set()
    files = []
    for r in results:
        fp = r["filepath"]
        if fp not in seen:
            seen.add(fp)
            files.append(fp)
    return " ".join(f'"{f}"' for f in files)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="PoyrazAI RAG Semantik Kod Arama")
    parser.add_argument("query", help="Arama sorgusu")
    parser.add_argument("-n", "--results", type=int, default=5, help="Sonuc sayisi (varsayilan: 5)")
    parser.add_argument("-e", "--ext", help="Uzanti filtresi (orn: .py, .js)")
    parser.add_argument("--aider", action="store_true", help="Aider --read formati cikti ver")
    args = parser.parse_args()

    results = search(args.query, n_results=args.results, extension_filter=args.ext)

    if args.aider:
        print(export_for_aider(results))
    else:
        print_results(results, args.query)
