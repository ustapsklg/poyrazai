"""
Code Intelligence Microservice — SQLite FTS5 Database
Workspace dosyalarını index'ler: full-text search + embedding vektörleri.
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
import time
from pathlib import Path
from typing import Any, Optional


DB_FILENAME = ".code_intel.db"

# Index'lenecek dosya uzantıları
INDEXED_EXTENSIONS = {
    ".py", ".js", ".jsx", ".ts", ".tsx", ".go", ".rs", ".c", ".cpp",
    ".h", ".hpp", ".java", ".cs", ".rb", ".php", ".sh", ".md",
    ".yaml", ".yml", ".toml", ".json", ".txt",
}

# Noise dizinler
EXCLUDE_DIRS = {
    "__pycache__", ".git", "node_modules", ".venv", "venv",
    "dist", "build", ".pi", "target", "vendor",
    "open-webui-data", "Eski_Sistem_Arsivi", "models", "llama_cpp", ".pytest_cache"
}

# Maksimum dosya boyutu (1 MB)
MAX_FILE_BYTES = 1_024 * 1_024


class CodeDB:
    """SQLite FTS5 tabanlı kod indexleme ve arama."""

    def __init__(self, workspace: str | Path):
        self.workspace = Path(workspace).resolve()
        self.db_path = self.workspace / DB_FILENAME
        self._conn: Optional[sqlite3.Connection] = None
        self._init_db()

    def _get_conn(self) -> sqlite3.Connection:
        if self._conn is None:
            self._conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
            self._conn.row_factory = sqlite3.Row
            self._conn.execute("PRAGMA journal_mode=WAL")
            self._conn.execute("PRAGMA synchronous=NORMAL")
        return self._conn

    def _init_db(self) -> None:
        conn = self._get_conn()
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS files (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                path TEXT UNIQUE NOT NULL,
                hash TEXT NOT NULL,
                size INTEGER,
                indexed_at REAL,
                language TEXT
            );

            CREATE TABLE IF NOT EXISTS chunks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                file_id INTEGER REFERENCES files(id) ON DELETE CASCADE,
                chunk_index INTEGER,
                start_line INTEGER,
                end_line INTEGER,
                content TEXT NOT NULL,
                embedding BLOB  -- JSON float array, nullable
            );

            CREATE VIRTUAL TABLE IF NOT EXISTS chunks_fts USING fts5(
                content,
                content_rowid=id,
                tokenize='unicode61 remove_diacritics 2'
            );

            CREATE TRIGGER IF NOT EXISTS chunks_ai
                AFTER INSERT ON chunks BEGIN
                    INSERT INTO chunks_fts(rowid, content) VALUES (new.id, new.content);
                END;

            CREATE TRIGGER IF NOT EXISTS chunks_ad
                AFTER DELETE ON chunks BEGIN
                    INSERT INTO chunks_fts(chunks_fts, rowid, content) VALUES ('delete', old.id, old.content);
                END;

            CREATE TRIGGER IF NOT EXISTS chunks_au
                AFTER UPDATE ON chunks BEGIN
                    INSERT INTO chunks_fts(chunks_fts, rowid, content) VALUES ('delete', old.id, old.content);
                    INSERT INTO chunks_fts(rowid, content) VALUES (new.id, new.content);
                END;
            """
        )
        conn.commit()

    def _file_hash(self, content: bytes) -> str:
        return hashlib.sha256(content).hexdigest()[:16]

    def _detect_language(self, path: Path) -> str:
        ext_map = {
            ".py": "python", ".js": "javascript", ".jsx": "javascript",
            ".ts": "typescript", ".tsx": "tsx", ".go": "go", ".rs": "rust",
            ".c": "c", ".cpp": "cpp", ".h": "c", ".hpp": "cpp",
            ".java": "java", ".cs": "csharp", ".rb": "ruby", ".php": "php",
            ".sh": "bash", ".md": "markdown", ".json": "json",
            ".yaml": "yaml", ".yml": "yaml", ".toml": "toml",
        }
        return ext_map.get(path.suffix.lower(), "text")

    def _chunk_content(self, content: str, chunk_size: int = 100) -> list[tuple[int, int, str]]:
        """Dosyayı satır bazlı chunk'lara böl. Returns: [(start_line, end_line, text), ...]"""
        lines = content.splitlines()
        chunks = []
        for i in range(0, len(lines), chunk_size):
            chunk_lines = lines[i:i + chunk_size]
            chunks.append((i + 1, i + len(chunk_lines), "\n".join(chunk_lines)))
        return chunks

    def index_file(self, file_path: Path) -> bool:
        """Tek dosyayı index'le. True döner başarıysa."""
        if file_path.suffix.lower() not in INDEXED_EXTENSIONS:
            return False
        try:
            stat = file_path.stat()
            if stat.st_size > MAX_FILE_BYTES:
                return False
            content_bytes = file_path.read_bytes()
            content = content_bytes.decode("utf-8", errors="replace")
        except Exception:
            return False

        file_hash = self._file_hash(content_bytes)
        try:
            rel_path = str(file_path.relative_to(self.workspace))
        except ValueError:
            rel_path = str(file_path)

        conn = self._get_conn()
        existing = conn.execute(
            "SELECT id, hash FROM files WHERE path = ?", (rel_path,)
        ).fetchone()

        if existing and existing["hash"] == file_hash:
            return True  # Değişmemiş, skip

        # Insert/update file record
        if existing:
            file_id = existing["id"]
            conn.execute(
                "UPDATE files SET hash=?, size=?, indexed_at=?, language=? WHERE id=?",
                (file_hash, stat.st_size, time.time(), self._detect_language(file_path), file_id),
            )
            conn.execute("DELETE FROM chunks WHERE file_id=?", (file_id,))
        else:
            cur = conn.execute(
                "INSERT INTO files (path, hash, size, indexed_at, language) VALUES (?,?,?,?,?)",
                (rel_path, file_hash, stat.st_size, time.time(), self._detect_language(file_path)),
            )
            file_id = cur.lastrowid

        # Chunk ve index
        for idx, (start, end, chunk_text) in enumerate(self._chunk_content(content)):
            conn.execute(
                "INSERT INTO chunks (file_id, chunk_index, start_line, end_line, content) VALUES (?,?,?,?,?)",
                (file_id, idx, start, end, chunk_text),
            )

        conn.commit()
        return True

    def index_workspace(self, progress_callback=None) -> dict[str, int]:
        """Tüm workspace'i index'le."""
        indexed = skipped = errors = 0

        for f in sorted(self.workspace.rglob("*")):
            if f.is_dir():
                continue
            if any(ex in f.parts for ex in EXCLUDE_DIRS):
                continue
            if f.suffix.lower() not in INDEXED_EXTENSIONS:
                continue
            try:
                ok = self.index_file(f)
                if ok:
                    indexed += 1
                else:
                    skipped += 1
            except Exception:
                errors += 1

            if progress_callback:
                progress_callback(indexed, skipped, errors)

        return {"indexed": indexed, "skipped": skipped, "errors": errors}

    def fts_search(
        self,
        query: str,
        max_results: int = 20,
        language: str | None = None,
    ) -> list[dict[str, Any]]:
        """FTS5 ile tam metin arama."""
        conn = self._get_conn()

        lang_filter = ""
        params: list[Any] = [query, max_results]
        if language:
            lang_filter = "AND f.language = ?"
            params.insert(1, language)

        sql = f"""
            SELECT
                f.path,
                c.start_line,
                c.end_line,
                snippet(chunks_fts, 0, '[', ']', '...', 20) as snippet,
                rank
            FROM chunks_fts
            JOIN chunks c ON chunks_fts.rowid = c.id
            JOIN files f ON c.file_id = f.id
            WHERE chunks_fts MATCH ?
            {lang_filter}
            ORDER BY rank
            LIMIT ?
        """

        try:
            rows = conn.execute(sql, params).fetchall()
        except Exception as e:
            return [{"error": str(e)}]

        return [
            {
                "file": row["path"],
                "start_line": row["start_line"],
                "end_line": row["end_line"],
                "snippet": row["snippet"],
            }
            for row in rows
        ]

    def get_indexed_files(self) -> list[dict[str, Any]]:
        """Index'lenmiş dosyaların listesi."""
        conn = self._get_conn()
        rows = conn.execute(
            "SELECT path, language, size, indexed_at FROM files ORDER BY path"
        ).fetchall()
        return [dict(r) for r in rows]

    def get_stats(self) -> dict[str, int]:
        conn = self._get_conn()
        file_count = conn.execute("SELECT COUNT(*) FROM files").fetchone()[0]
        chunk_count = conn.execute("SELECT COUNT(*) FROM chunks").fetchone()[0]
        return {"files": file_count, "chunks": chunk_count}

    def close(self) -> None:
        if self._conn:
            self._conn.close()
            self._conn = None


# Workspace → CodeDB cache (in-process)
_db_cache: dict[str, CodeDB] = {}


def get_db(workspace: str | Path) -> CodeDB:
    key = str(Path(workspace).resolve())
    if key not in _db_cache:
        _db_cache[key] = CodeDB(workspace)
    return _db_cache[key]
