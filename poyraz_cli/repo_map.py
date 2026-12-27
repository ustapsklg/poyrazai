"""
PoyrazAI AST Repo Map Generator
Projedeki tüm kod dosyalarını AST (Abstract Syntax Tree) seviyesinde analiz eder.
Dosyaların tüm metnini okumak yerine sadece:
  - Sınıf (Class) adları ve kalıtımları
  - Fonksiyon / Metot (def/fn/function) imzaları ve docstring'leri
  - Import ve export bağımlılıklarını
çıkartarak modele kompakt (1024-2048 token) bir proje mimari haritası sunar.
"""

import ast
import os
import re
from pathlib import Path
from typing import Dict, List, Optional, Set

# Atlanan dizinler
SKIP_DIRS = {
    "__pycache__", ".git", "node_modules", ".venv", "venv",
    "dist", "build", ".idea", ".vscode", "chroma_db",
    "open-webui-data", ".gemini", "tmp", "temp", "rag",
}

# Desteklenen uzantılar
SUPPORTED_EXTENSIONS = {
    ".py", ".js", ".ts", ".jsx", ".tsx",
    ".cpp", ".c", ".h", ".hpp",
    ".cs", ".go", ".rs", ".java",
}


class PythonASTParser:
    """Python dosyaları için Python'un yerleşik `ast` modülünü kullanan kesin ayrıştırıcı."""

    @staticmethod
    def parse(code: str) -> Dict[str, List[str]]:
        tree = ast.parse(code)
        imports = []
        classes = []
        functions = []

        for node in ast.iter_child_nodes(tree):
            if isinstance(node, ast.Import):
                for n in node.names:
                    imports.append(f"import {n.name}")
            elif isinstance(node, ast.ImportFrom):
                mod = node.module or ""
                names = ", ".join(n.name for n in node.names)
                imports.append(f"from {mod} import {names}")
            elif isinstance(node, ast.ClassDef):
                bases = [ast.unparse(b) for b in node.bases]
                base_str = f"({', '.join(bases)})" if bases else ""
                methods = []
                for sub in node.body:
                    if isinstance(sub, (ast.FunctionDef, ast.AsyncFunctionDef)):
                        args = [a.arg for a in sub.args.args]
                        methods.append(f"    def {sub.name}({', '.join(args)})")
                classes.append(f"class {node.name}{base_str}:\n" + ("\n".join(methods) if methods else "    pass"))
            elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                args = [a.arg for a in node.args.args]
                is_async = "async " if isinstance(node, ast.AsyncFunctionDef) else ""
                functions.append(f"{is_async}def {node.name}({', '.join(args)})")

        return {
            "imports": imports,
            "classes": classes,
            "functions": functions,
        }


class GenericCodeParser:
    """JS, TS, C++, C#, Go, Rust için regex tabanlı hızlı AST çıkarıcı."""

    FUNC_REGEX = re.compile(
        r"(?:export\s+)?(?:async\s+)?(?:function\s+([a-zA-Z0-9_$]+)\s*\((.*?)\)|"
        r"(?:const|let|var)\s+([a-zA-Z0-9_$]+)\s*=\s*(?:async\s*)?\((.*?)\)\s*=>|"
        r"(?:pub\s+)?fn\s+([a-zA-Z0-9_]+)\s*\((.*?)\)|"
        r"(?:func\s+)?(?:\([a-zA-Z0-9_*\s]+\)\s+)?([a-zA-Z0-9_]+)\s*\((.*?)\))"
    )
    CLASS_REGEX = re.compile(r"(?:export\s+)?(?:class|struct|interface)\s+([a-zA-Z0-9_$]+)(?:\s+extends\s+[a-zA-Z0-9_$]+)?")

    @classmethod
    def parse(cls, code: str) -> Dict[str, List[str]]:
        classes = []
        functions = []
        for line in code.splitlines():
            line_str = line.strip()
            # Sınıf tespiti
            c_match = cls.CLASS_REGEX.search(line_str)
            if c_match:
                classes.append(c_match.group(0))
            # Fonksiyon tespiti
            f_match = cls.FUNC_REGEX.search(line_str)
            if f_match:
                name = next(g for g in f_match.groups() if g)
                functions.append(f"fn {name}()")

        return {
            "imports": [],
            "classes": classes[:10],
            "functions": functions[:15],
        }


class RepoMap:
    """Projenin tamamı için AST Repo Map oluşturucu."""

    def __init__(self, root_dir: Path, max_files: int = 50):
        self.root_dir = Path(root_dir).resolve()
        self.max_files = max_files

    def collect_files(self) -> List[Path]:
        files = []
        try:
            for fpath in self.root_dir.rglob("*"):
                try:
                    if any(skip in fpath.parts for skip in SKIP_DIRS):
                        continue
                    if not fpath.is_file():
                        continue
                    if fpath.suffix.lower() not in SUPPORTED_EXTENSIONS:
                        continue
                    if fpath.stat().st_size > 500 * 1024:  # 500KB üstü atla
                        continue
                    files.append(fpath)
                except (OSError, PermissionError):
                    continue
        except Exception:
            pass
        return sorted(files, key=lambda p: str(p).lower())[: self.max_files]

    def build_map(self) -> str:
        """Tüm projenin AST Repo Haritasını üretir."""
        files = self.collect_files()
        if not files:
            return "Projede desteklenen kod dosyasi bulunamadi."

        output_lines = [
            "=== PROJE AST REPO HARITASI (" + str(len(files)) + " dosya) ===",
        ]

        for fpath in files:
            rel_path = fpath.relative_to(self.root_dir)
            ext = fpath.suffix.lower()

            try:
                content = fpath.read_text(encoding="utf-8", errors="replace")
            except Exception:
                continue

            parsed: Optional[Dict[str, List[str]]] = None
            if ext == ".py":
                try:
                    parsed = PythonASTParser.parse(content)
                except Exception:
                    parsed = GenericCodeParser.parse(content)
            else:
                parsed = GenericCodeParser.parse(content)

            output_lines.append(f"\n[FILE] {rel_path}")

            # Sınıfları listele
            if parsed.get("classes"):
                for c in parsed["classes"]:
                    for c_line in c.splitlines():
                        output_lines.append(f"   {c_line}")

            # Bağımsız fonksiyonları listele
            if parsed.get("functions"):
                for f in parsed["functions"]:
                    output_lines.append(f"   * {f}")

            # Hiç sınıf/fonksiyon yoksa dosya boyutunu belirt
            if not parsed.get("classes") and not parsed.get("functions"):
                output_lines.append("   (Yapilandirma / Script)")

        return "\n".join(output_lines)
