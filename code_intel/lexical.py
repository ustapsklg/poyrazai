"""
Code Intelligence Microservice — Lexical Search (ripgrep wrapper)
Hızlı, filtrelenmiş, context-safe ripgrep arama.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path
from typing import Any


# ripgrep binary path
_RG_CMD: str | None = shutil.which("rg")

# Yok ise fallback: llama.cpp / bin içinden dene
if _RG_CMD is None:
    import os
    _env_rg = os.getenv("POYRAZAI_RIPGREP_PATH")
    _candidates = ([_env_rg] if _env_rg else []) + [
        str(Path(__file__).resolve().parent.parent / "llama_cpp" / "rg.exe"),
        r"C:\Program Files\Git\usr\bin\grep.exe",
    ]
    for c in _candidates:
        if Path(c).exists():
            _RG_CMD = c
            break


MAX_RESULTS = 50
MAX_CONTEXT_LINES = 3
MAX_LINE_LEN = 200


def _truncate_line(s: str, max_len: int = MAX_LINE_LEN) -> str:
    if len(s) > max_len:
        return s[:max_len] + " [...]"
    return s


def search_lexical(
    query: str,
    workspace: str | Path,
    file_extensions: list[str] | None = None,
    max_results: int = MAX_RESULTS,
    context_lines: int = 0,
    case_insensitive: bool = True,
    fixed_strings: bool = True,
) -> dict[str, Any]:
    """
    ripgrep ile lexical arama yap. Sonuçları normalize et.
    """
    root = Path(workspace)
    if not root.exists():
        return {"error": f"Workspace not found: {workspace}", "results": []}

    if _RG_CMD is None:
        return _python_fallback_search(query, root, max_results, case_insensitive)

    cmd = [_RG_CMD]

    if case_insensitive:
        cmd.append("-i")
    if fixed_strings:
        cmd.append("-F")  # literal string match

    # JSON output
    cmd += ["--json", "--max-count", str(max_results)]

    # Context lines
    if context_lines > 0:
        cmd += ["-C", str(min(context_lines, MAX_CONTEXT_LINES))]

    # Extension filter
    if file_extensions:
        for ext in file_extensions:
            ext = ext.lstrip(".")
            cmd += ["-t", ext] if _is_rg_type(ext) else ["-g", f"*.{ext}"]

    # Exclude noise
    cmd += [
        "--glob", "!**/.git/**",
        "--glob", "!**/node_modules/**",
        "--glob", "!**/__pycache__/**",
        "--glob", "!**/*.pyc",
        "--glob", "!**/.venv/**",
        "--glob", "!**/dist/**",
        "--glob", "!**/build/**",
        "--glob", "!**/.pi/**",
    ]

    cmd += [query, str(root)]

    try:
        proc = subprocess.run(
            cmd, capture_output=True, text=True, timeout=15, encoding="utf-8", errors="replace"
        )
    except subprocess.TimeoutExpired:
        return {"error": "Search timed out (15s)", "results": []}
    except Exception as e:
        return {"error": str(e), "results": []}

    # Parse JSON Lines output
    results: list[dict[str, Any]] = []
    match_count = 0

    for line in proc.stdout.splitlines():
        if not line.strip():
            continue
        try:
            obj = json.loads(line)
        except json.JSONDecodeError:
            continue

        if obj.get("type") == "match":
            data = obj.get("data", {})
            path_info = data.get("path", {})
            file_path = path_info.get("text", "")

            lines_data = data.get("lines", {})
            text = lines_data.get("text", "").rstrip("\n")
            text = _truncate_line(text)

            line_number = data.get("line_number", 0)

            try:
                rel_path = str(Path(file_path).relative_to(root))
            except ValueError:
                rel_path = file_path

            results.append(
                {
                    "file": rel_path,
                    "line": line_number,
                    "text": text,
                }
            )
            match_count += 1
            if match_count >= max_results:
                break

    total_note = ""
    if match_count >= max_results:
        total_note = f"Results capped at {max_results}. Narrow your query for more precision."

    return {
        "query": query,
        "workspace": str(root),
        "count": match_count,
        "note": total_note,
        "results": results,
    }


def _is_rg_type(ext: str) -> bool:
    """ripgrep'in -t flag'i ile desteklediği dil tipleri."""
    supported = {
        "py", "js", "ts", "go", "rs", "c", "cpp", "java", "cs", "rb",
        "php", "sh", "html", "css", "json", "yaml", "toml", "md",
    }
    return ext in supported


def _python_fallback_search(
    query: str,
    root: Path,
    max_results: int,
    case_insensitive: bool,
) -> dict[str, Any]:
    """ripgrep yoksa Python ile basit grep."""
    results: list[dict[str, Any]] = []
    compare_q = query.lower() if case_insensitive else query
    _exclude = {"__pycache__", ".git", "node_modules", ".venv", "dist", "build", ".pi"}

    for f in sorted(root.rglob("*")):
        if f.is_dir():
            continue
        if any(ex in f.parts for ex in _exclude):
            continue
        try:
            lines = f.read_text(encoding="utf-8", errors="replace").splitlines()
        except Exception:
            continue

        for i, line in enumerate(lines, 1):
            cmp_line = line.lower() if case_insensitive else line
            if compare_q in cmp_line:
                try:
                    rel = str(f.relative_to(root))
                except ValueError:
                    rel = str(f)
                results.append({"file": rel, "line": i, "text": _truncate_line(line.strip())})
                if len(results) >= max_results:
                    return {
                        "query": query,
                        "workspace": str(root),
                        "count": len(results),
                        "note": f"Python fallback (rg not found). Capped at {max_results}.",
                        "results": results,
                    }

    return {
        "query": query,
        "workspace": str(root),
        "count": len(results),
        "note": "Python fallback (rg not found).",
        "results": results,
    }


def format_results_for_llm(result: dict[str, Any], max_results: int = 20) -> str:
    """
    Arama sonuçlarını LLM context'ine uygun kısa formata çevir.
    """
    if "error" in result:
        return f"[Search error] {result['error']}"

    count = result.get("count", 0)
    query = result.get("query", "")
    note = result.get("note", "")
    results = result.get("results", [])[:max_results]

    lines = [f"Search: '{query}' → {count} result(s)"]
    if note:
        lines.append(f"Note: {note}")
    lines.append("")

    for r in results:
        lines.append(f"  {r['file']}:{r['line']}: {r['text']}")

    return "\n".join(lines)
