"""
Code Intelligence Microservice — AST Parser
Tree-sitter tabanlı sembol çıkarımı: fonksiyon, sınıf, import, method.
"""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any, Optional

from tree_sitter_language_pack import get_parser

# Desteklenen dil → tree-sitter grammar eşlemesi
LANG_MAP: dict[str, str] = {
    ".py": "python",
    ".js": "javascript",
    ".jsx": "javascript",
    ".ts": "typescript",
    ".tsx": "tsx",
    ".go": "go",
    ".rs": "rust",
    ".c": "c",
    ".cpp": "cpp",
    ".cc": "cpp",
    ".h": "c",
    ".hpp": "cpp",
    ".java": "java",
    ".cs": "c_sharp",
    ".rb": "ruby",
    ".php": "php",
    ".sh": "bash",
    ".yaml": "yaml",
    ".yml": "yaml",
    ".toml": "toml",
    ".json": "json",
}

# Her dil için yakalanacak node type'ları
SYMBOL_NODES: dict[str, list[str]] = {
    "python": [
        "function_definition",
        "async_function_definition",
        "class_definition",
        "import_statement",
        "import_from_statement",
    ],
    "javascript": [
        "function_declaration",
        "function_expression",
        "arrow_function",
        "class_declaration",
        "method_definition",
        "import_statement",
    ],
    "typescript": [
        "function_declaration",
        "function_expression",
        "arrow_function",
        "class_declaration",
        "method_definition",
        "interface_declaration",
        "type_alias_declaration",
        "import_statement",
    ],
    "tsx": [
        "function_declaration",
        "arrow_function",
        "class_declaration",
        "method_definition",
        "import_statement",
    ],
    "go": [
        "function_declaration",
        "method_declaration",
        "type_declaration",
        "import_declaration",
    ],
    "rust": [
        "function_item",
        "impl_item",
        "struct_item",
        "enum_item",
        "trait_item",
        "use_declaration",
    ],
    "c": ["function_definition", "struct_specifier", "enum_specifier"],
    "cpp": [
        "function_definition",
        "class_specifier",
        "struct_specifier",
        "namespace_definition",
    ],
    "java": [
        "class_declaration",
        "method_declaration",
        "interface_declaration",
        "import_declaration",
    ],
    "c_sharp": [
        "class_declaration",
        "method_declaration",
        "interface_declaration",
        "using_directive",
    ],
}

# Parsers cache
_parser_cache: dict[str, Any] = {}


def _get_parser(lang: str) -> Any | None:
    """Tree-sitter parser döndür (cache'li)."""
    if lang in _parser_cache:
        return _parser_cache[lang]
    try:
        parser = get_parser(lang)
        _parser_cache[lang] = parser
        return parser
    except Exception:
        _parser_cache[lang] = None
        return None


def _get_name_from_node(node: Any, src_bytes: bytes) -> str:
    """Node'un 'name' child'ından identifier çıkar."""
    for child in node.children:
        if child.type in ("identifier", "name", "type_identifier"):
            return src_bytes[child.start_byte:child.end_byte].decode("utf-8", errors="replace")
    return "<anonymous>"


def extract_symbols(file_path: str | Path) -> list[dict[str, Any]]:
    """
    Dosyadaki tüm sembolleri çıkar.
    Returns: [{type, name, line, col, end_line}, ...]
    """
    path = Path(file_path)
    suffix = path.suffix.lower()
    lang = LANG_MAP.get(suffix)
    if not lang:
        return []

    try:
        src = path.read_bytes()
    except Exception:
        return []

    parser = _get_parser(lang)
    if parser is None:
        return []

    try:
        tree = parser.parse(src)
    except Exception:
        return []

    target_types = set(SYMBOL_NODES.get(lang, []))
    symbols: list[dict[str, Any]] = []

    def walk(node: Any) -> None:
        if node.type in target_types:
            name = _get_name_from_node(node, src)
            symbols.append(
                {
                    "type": node.type,
                    "name": name,
                    "line": node.start_point[0] + 1,
                    "col": node.start_point[1],
                    "end_line": node.end_point[0] + 1,
                    "file": str(path),
                }
            )
        for child in node.children:
            walk(child)

    walk(tree.root_node)
    return symbols


def build_repo_map(
    workspace: str | Path,
    max_tokens: int = 2000,
    extensions: Optional[list[str]] = None,
    exclude_dirs: Optional[list[str]] = None,
) -> str:
    """
    Workspace'teki tüm dosyaların kompakt AST haritasını üret.
    max_tokens: kabaca token sınırı (4 karakter ≈ 1 token).
    """
    root = Path(workspace)
    if not root.exists():
        return f"[Error] Workspace not found: {workspace}"

    _exclude = set(exclude_dirs or [
        "__pycache__", ".git", "node_modules", ".venv", "dist", "build", ".pi",
        "open-webui-data", "Eski_Sistem_Arsivi", "models", "llama_cpp", ".pytest_cache"
    ])
    _exts = set(extensions or list(LANG_MAP.keys()))
    max_chars = max_tokens * 4

    lines: list[str] = [f"# Repo Map: {root.name}\n"]
    char_count = len(lines[0])

    def _short_type(t: str) -> str:
        mapping = {
            "function_definition": "fn",
            "async_function_definition": "async fn",
            "class_definition": "class",
            "function_declaration": "fn",
            "arrow_function": "arrow",
            "class_declaration": "class",
            "method_definition": "method",
            "method_declaration": "method",
            "interface_declaration": "interface",
            "type_alias_declaration": "type",
            "function_item": "fn",
            "impl_item": "impl",
            "struct_item": "struct",
            "enum_item": "enum",
            "trait_item": "trait",
            "import_statement": None,  # skip imports in map
            "import_from_statement": None,
            "import_declaration": None,
            "use_declaration": None,
            "using_directive": None,
        }
        return mapping.get(t, t)

    try:
        all_files = list(root.rglob("*"))
    except Exception:
        all_files = []

    for f in all_files:
        if any(ex in f.parts for ex in _exclude):
            continue
        try:
            if f.is_dir():
                continue
            if f.suffix.lower() not in _exts:
                continue
        except OSError:
            continue

        syms = extract_symbols(f)
        if not syms:
            continue

        try:
            rel = f.relative_to(root)
        except Exception:
            rel = f
        file_line = f"\n## {rel}\n"
        if char_count + len(file_line) > max_chars:
            lines.append("\n[... truncated for context limit]\n")
            break
        lines.append(file_line)
        char_count += len(file_line)

        for sym in syms:
            stype = _short_type(sym["type"])
            if stype is None:
                continue
            sym_line = f"  {stype} {sym['name']} (L{sym['line']})\n"
            if char_count + len(sym_line) > max_chars:
                lines.append("  [...]\n")
                break
            lines.append(sym_line)
            char_count += len(sym_line)

    return "".join(lines)


def find_symbol_in_workspace(
    symbol_name: str, workspace: str | Path, case_sensitive: bool = False
) -> list[dict[str, Any]]:
    """Workspace'te verilen isimde sembolü bul."""
    root = Path(workspace)
    _exclude = {
        "__pycache__", ".git", "node_modules", ".venv", "dist", "build", ".pi",
        "open-webui-data", "Eski_Sistem_Arsivi", "models", "llama_cpp", ".pytest_cache"
    }
    compare_name = symbol_name if case_sensitive else symbol_name.lower()

    try:
        all_files = list(root.rglob("*"))
    except Exception:
        all_files = []

    for f in all_files:
        if any(ex in f.parts for ex in _exclude):
            continue
        try:
            if f.is_dir() or f.suffix.lower() not in LANG_MAP:
                continue
        except OSError:
            continue

        for sym in extract_symbols(f):
            sym_cmp = sym["name"] if case_sensitive else sym["name"].lower()
            if compare_name in sym_cmp:
                results.append(sym)

    return results
