"""
Code Intelligence Microservice — FastAPI Server
Pi'nin custom tool'ları aracılığıyla çağrılır.
Port: 8765
"""

from __future__ import annotations

import asyncio
import time
from pathlib import Path
from typing import Any, Optional

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from code_intel.ast_parser import (
    build_repo_map,
    extract_symbols,
    find_symbol_in_workspace,
)
from code_intel.context_builder import build_context
from code_intel.db import get_db
from code_intel.lexical import format_results_for_llm, search_lexical

app = FastAPI(
    title="PoyrazAI Code Intelligence API",
    description="Tree-sitter + ripgrep + FTS5 hybrid code search for local coding agent",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ─────────────────────────────────────────────────────────────────────────────
# Health
# ─────────────────────────────────────────────────────────────────────────────


@app.get("/health")
async def health():
    return {"status": "ok", "service": "code_intel"}


# ─────────────────────────────────────────────────────────────────────────────
# Lexical Search (ripgrep)
# ─────────────────────────────────────────────────────────────────────────────


@app.get("/search/lexical")
async def search_code_lexical(
    q: str = Query(..., description="Search query"),
    workspace: str = Query(..., description="Absolute path to workspace"),
    extensions: Optional[str] = Query(None, description="Comma-separated extensions, e.g. py,ts"),
    max_results: int = Query(30, ge=1, le=100),
    case_insensitive: bool = Query(True),
    llm_format: bool = Query(True, description="Return LLM-friendly formatted string"),
):
    """Ripgrep ile lexical arama."""
    exts = [e.strip().lstrip(".") for e in extensions.split(",")] if extensions else None
    result = await asyncio.get_event_loop().run_in_executor(
        None,
        lambda: search_lexical(
            q, workspace, file_extensions=exts,
            max_results=max_results, case_insensitive=case_insensitive,
        ),
    )
    if llm_format:
        return {"text": format_results_for_llm(result, max_results=20)}
    return result


# ─────────────────────────────────────────────────────────────────────────────
# FTS5 Search (semantic-ish full-text)
# ─────────────────────────────────────────────────────────────────────────────


@app.get("/search/fts")
async def search_fts(
    q: str = Query(..., description="Full-text search query"),
    workspace: str = Query(..., description="Absolute path to workspace"),
    max_results: int = Query(20, ge=1, le=50),
    language: Optional[str] = Query(None),
):
    """SQLite FTS5 ile full-text arama."""
    db = get_db(workspace)
    results = await asyncio.get_event_loop().run_in_executor(
        None, lambda: db.fts_search(q, max_results=max_results, language=language)
    )
    lines = [f"FTS5 search: '{q}' → {len(results)} result(s)\n"]
    for r in results:
        if "error" in r:
            lines.append(f"  [error] {r['error']}\n")
        else:
            lines.append(f"  {r['file']}:{r['start_line']}: {r.get('snippet','')}\n")
    return {"text": "".join(lines), "raw": results}


# ─────────────────────────────────────────────────────────────────────────────
# AST / Symbol Map
# ─────────────────────────────────────────────────────────────────────────────


@app.get("/ast/map")
async def ast_map(
    workspace: str = Query(..., description="Absolute path to workspace"),
    file: Optional[str] = Query(None, description="Specific file (relative path)"),
    max_tokens: int = Query(1500, ge=100, le=4000),
):
    """
    Workspace veya tek dosya için kompakt AST haritası üret.
    """
    if file:
        # Tek dosya sembollerini listele
        target = Path(workspace) / file
        if not target.exists():
            raise HTTPException(status_code=404, detail=f"File not found: {file}")
        syms = await asyncio.get_event_loop().run_in_executor(
            None, lambda: extract_symbols(target)
        )
        lines = [f"## {file}\n"]
        for s in syms:
            lines.append(f"  {s['type'].split('_')[0]} {s['name']} (L{s['line']}-L{s['end_line']})\n")
        return {"text": "".join(lines), "symbols": syms}
    else:
        # Tüm workspace haritası
        repo_map = await asyncio.get_event_loop().run_in_executor(
            None, lambda: build_repo_map(workspace, max_tokens=max_tokens)
        )
        return {"text": repo_map}


@app.get("/ast/symbols")
async def find_symbol(
    q: str = Query(..., description="Symbol name to search"),
    workspace: str = Query(..., description="Absolute path to workspace"),
    case_sensitive: bool = Query(False),
):
    """Workspace'te sembol ara (fonksiyon, sınıf, method)."""
    results = await asyncio.get_event_loop().run_in_executor(
        None, lambda: find_symbol_in_workspace(q, workspace, case_sensitive=case_sensitive)
    )
    lines = [f"Symbol search: '{q}' → {len(results)} result(s)\n"]
    for r in results:
        lines.append(f"  {r['file']}:{r['line']} [{r['type'].split('_')[0]}] {r['name']}\n")
    return {"text": "".join(lines), "symbols": results}


# ─────────────────────────────────────────────────────────────────────────────
# Context Builder
# ─────────────────────────────────────────────────────────────────────────────


class ContextRequest(BaseModel):
    task: str
    workspace: str
    extra_files: list[str] = []
    include_repo_map: bool = True
    max_tokens: int = 16_000


@app.post("/context/build")
async def build_task_context(req: ContextRequest):
    """
    Görev için otomatik, compact context üret.
    Repo map + lexical search + FTS5 → top-K dosya snippet'leri.
    """
    result = await asyncio.get_event_loop().run_in_executor(
        None,
        lambda: build_context(
            req.task,
            req.workspace,
            extra_files=req.extra_files,
            include_repo_map=req.include_repo_map,
            max_tokens=req.max_tokens,
        ),
    )
    return result


# ─────────────────────────────────────────────────────────────────────────────
# Index Management
# ─────────────────────────────────────────────────────────────────────────────


@app.post("/index")
async def index_workspace(workspace: str = Query(...)):
    """Workspace'i FTS5 için index'le."""
    db = get_db(workspace)
    t0 = time.time()
    stats = await asyncio.get_event_loop().run_in_executor(
        None, db.index_workspace
    )
    elapsed = round(time.time() - t0, 2)
    return {**stats, "elapsed_sec": elapsed, "workspace": workspace}


@app.get("/index/stats")
async def index_stats(workspace: str = Query(...)):
    """Index istatistikleri."""
    db = get_db(workspace)
    return db.get_stats()


# ─────────────────────────────────────────────────────────────────────────────
# Entry point
# ─────────────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    import uvicorn

    import os
    uvicorn.run("code_intel.server:app", host=os.getenv("CODE_INTEL_HOST", "127.0.0.1"), port=int(os.getenv("CODE_INTEL_PORT", "8765")), reload=False)
