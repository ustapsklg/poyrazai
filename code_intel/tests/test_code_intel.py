"""
Code Intel Microservice Tests
"""

import sys
from pathlib import Path

# Proje kökünü path'e ekle
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

import pytest

from code_intel.ast_parser import extract_symbols, build_repo_map, find_symbol_in_workspace
from code_intel.lexical import search_lexical, format_results_for_llm
from code_intel.db import CodeDB
from code_intel.context_builder import _extract_keywords


WORKSPACE = Path(__file__).parent.parent.parent  # LocalAI kök dizini


class TestAstParser:
    def test_extract_symbols_python(self, tmp_path):
        """Python dosyasından sembol çıkarımı."""
        f = tmp_path / "test.py"
        f.write_text(
            "class MyClass:\n    def method(self):\n        pass\n\ndef standalone():\n    pass\n"
        )
        syms = extract_symbols(f)
        names = {s["name"] for s in syms}
        assert "MyClass" in names
        assert "method" in names
        assert "standalone" in names

    def test_extract_symbols_unsupported_ext(self, tmp_path):
        """Desteklenmeyen uzantı → boş liste."""
        f = tmp_path / "file.xyz"
        f.write_text("nothing")
        assert extract_symbols(f) == []

    def test_build_repo_map_returns_string(self):
        """Repo map string döner ve boş değil."""
        result = build_repo_map(WORKSPACE, max_tokens=500)
        assert isinstance(result, str)
        assert len(result) > 0


class TestLexical:
    def test_search_returns_dict(self):
        """Lexical arama dict döner."""
        result = search_lexical("import", str(WORKSPACE), max_results=5)
        assert isinstance(result, dict)
        assert "results" in result

    def test_search_no_crash_on_nonexistent(self, tmp_path):
        """Var olmayan workspace'de arama → error key."""
        result = search_lexical("test", str(tmp_path / "nonexistent"))
        assert "error" in result

    def test_format_results_for_llm(self):
        """LLM formatı string döner."""
        result = search_lexical("def ", str(WORKSPACE), max_results=3)
        formatted = format_results_for_llm(result)
        assert isinstance(formatted, str)
        assert "Search:" in formatted


class TestDB:
    def test_index_and_search(self, tmp_path):
        """Index + FTS5 arama çalışıyor mu?"""
        f = tmp_path / "sample.py"
        f.write_text("def authenticate_user(username, password):\n    pass\n")
        db = CodeDB(tmp_path)
        ok = db.index_file(f)
        assert ok
        results = db.fts_search("authenticate_user", max_results=5)
        assert len(results) > 0
        assert "sample.py" in results[0]["file"]
        db.close()

    def test_stats(self, tmp_path):
        """Index istatistikleri."""
        db = CodeDB(tmp_path)
        f = tmp_path / "mod.py"
        f.write_text("x = 1\n")
        db.index_file(f)
        stats = db.get_stats()
        assert stats["files"] >= 1
        db.close()


class TestContextBuilder:
    def test_keyword_extraction(self):
        """Keyword çıkarımı çalışıyor."""
        kws = _extract_keywords("Fix the authentication bug in the login function")
        assert len(kws) > 0
        assert any(k in {"authentication", "login", "function", "Fix"} for k in kws)

    def test_keywords_exclude_stopwords(self):
        kws = _extract_keywords("fix the bug")
        lowered = [k.lower() for k in kws]
        assert "the" not in lowered
