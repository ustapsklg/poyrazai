"""
Code Intelligence Microservice — Context Builder
Görev için gerekli dosyaları ve sembolleri seç, compact context üret.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from code_intel.ast_parser import build_repo_map, extract_symbols
from code_intel.db import get_db
from code_intel.lexical import format_results_for_llm, search_lexical

MAX_CONTEXT_CHARS = 16_000 * 4   # 16K token ≈ 64K karakter
MAX_FILE_SNIPPET_LINES = 80
MAX_FILES_IN_CONTEXT = 6
MAX_SEARCH_RESULTS = 15


def _extract_keywords(task: str) -> list[str]:
    """Görev metninden arama keyword'leri çıkar."""
    # Stop words
    stop = {
        "the", "a", "an", "is", "are", "was", "were", "be", "been",
        "do", "does", "did", "have", "has", "had", "and", "or", "but",
        "in", "on", "at", "to", "for", "of", "with", "this", "that",
        "it", "as", "by", "from", "how", "what", "when", "where", "why",
        "can", "should", "would", "could", "will", "fix", "bug", "find",
        "make", "add", "remove", "change", "update", "get", "set",
        "bul", "düzelt", "ekle", "sil", "değiştir", "yap", "kullan",
        "bir", "ve", "ile", "için", "bu", "şu", "da", "de", "mi",
    }
    words = re.findall(r"[A-Za-zÇçĞğİıÖöŞşÜü][A-Za-zÇçĞğİıÖöŞşÜü0-9_]{2,}", task)
    keywords = []
    seen = set()
    for w in words:
        wl = w.lower()
        if wl not in stop and wl not in seen:
            keywords.append(w)
            seen.add(wl)
    return keywords[:8]  # max 8 keyword


def _read_file_snippet(
    file_path: str | Path,
    workspace: str | Path,
    start_line: int = 1,
    max_lines: int = MAX_FILE_SNIPPET_LINES,
) -> str:
    """Dosyanın belirli satır aralığını oku."""
    path = Path(file_path)
    if not path.is_absolute():
        path = Path(workspace) / file_path
    try:
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
        start = max(0, start_line - 1)
        snippet_lines = lines[start : start + max_lines]
        rel = str(Path(file_path))
        header = f"### {rel} (L{start+1}-L{start+len(snippet_lines)})\n```\n"
        footer = "\n```\n"
        return header + "\n".join(snippet_lines) + footer
    except Exception as e:
        return f"[Error reading {file_path}: {e}]\n"


def _score_files(
    search_results: list[dict[str, Any]], fts_results: list[dict[str, Any]]
) -> list[tuple[str, int]]:
    """Dosyaların önem skorunu hesapla."""
    scores: dict[str, int] = {}
    for r in search_results:
        f = r.get("file", "")
        scores[f] = scores.get(f, 0) + 2
    for r in fts_results:
        f = r.get("file", "")
        scores[f] = scores.get(f, 0) + 1
    return sorted(scores.items(), key=lambda x: -x[1])


def build_context(
    task: str,
    workspace: str | Path,
    extra_files: list[str] | None = None,
    include_repo_map: bool = True,
    max_tokens: int = 16_000,
) -> dict[str, Any]:
    """
    Görev için otomatik context oluştur.
    Returns:
        {
            "context": str,           # LLM'e gönderilecek context
            "char_count": int,
            "token_estimate": int,
            "files_included": list[str],
            "keywords": list[str],
        }
    """
    root = Path(workspace)
    max_chars = max_tokens * 4
    parts: list[str] = []
    char_count = 0
    files_included: list[str] = []

    keywords = _extract_keywords(task)

    # 1. Repo map (eğer isteniyorsa ve yer varsa)
    if include_repo_map:
        repo_map_tokens = min(1000, max_tokens // 8)
        repo_map = build_repo_map(workspace, max_tokens=repo_map_tokens)
        rm_text = f"## Repository Structure\n{repo_map}\n\n"
        if char_count + len(rm_text) < max_chars * 0.3:  # max %30
            parts.append(rm_text)
            char_count += len(rm_text)

    # 2. Lexical search ile ilgili dosyaları bul
    all_search_results: list[dict[str, Any]] = []
    for kw in keywords[:4]:
        result = search_lexical(kw, workspace, max_results=10)
        all_search_results.extend(result.get("results", []))

    # 3. FTS5 search
    db = get_db(workspace)
    fts_results = db.fts_search(task, max_results=MAX_SEARCH_RESULTS)

    # 4. Dosya skorlama
    scored_files = _score_files(all_search_results, fts_results)

    # 5. Extra dosyalar (kullanıcının @dosya belirtmesi gibi)
    extra_set: list[tuple[str, int]] = [(f, 999) for f in (extra_files or [])]
    all_files = extra_set + [f for f in scored_files if f[0] not in dict(extra_set)]

    # 6. Dosya snippet'lerini ekle
    file_section_parts: list[str] = []
    file_section_chars = 0
    file_budget = max_chars - char_count - 2000  # 2000 char buffer

    for file_rel, score in all_files[:MAX_FILES_IN_CONTEXT * 2]:
        if len(files_included) >= MAX_FILES_IN_CONTEXT:
            break
        snippet = _read_file_snippet(file_rel, workspace)
        if file_section_chars + len(snippet) > file_budget:
            if files_included:
                break
            # İlk dosya için kısalt
            snippet = snippet[:file_budget // 2] + "\n[... truncated]\n```\n"

        file_section_parts.append(snippet)
        file_section_chars += len(snippet)
        files_included.append(file_rel)

    if file_section_parts:
        section = "## Relevant Files\n\n" + "\n".join(file_section_parts)
        parts.append(section)
        char_count += file_section_chars + len("## Relevant Files\n\n")

    # 7. Search summary (geriye kalan yer varsa)
    if all_search_results and char_count < max_chars - 2000:
        summary_results = [r for r in all_search_results if r.get("file") not in files_included][:10]
        if summary_results:
            lines = ["## Other Matches\n"]
            for r in summary_results:
                line = f"  {r['file']}:{r['line']}: {r['text']}\n"
                if char_count + len(line) > max_chars:
                    break
                lines.append(line)
                char_count += len(line)
            parts.append("".join(lines))

    context = "\n".join(parts)
    return {
        "context": context,
        "char_count": len(context),
        "token_estimate": len(context) // 4,
        "files_included": files_included,
        "keywords": keywords,
    }
