"""
PoyrazAI — Local Coding Agent Benchmark Suite
Measures:
  - Tokens/sec and Time To First Token (TTFT)
  - VRAM and RAM usage (RX 7800 XT + system RAM)
  - Code search latency (ripgrep vs AST map vs FTS5)
  - Real coding scenario test
"""

import json
import os
import sys
import time
from pathlib import Path
from typing import Any, Dict

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8")

import psutil
import requests

# Root directory
ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from code_intel.ast_parser import build_repo_map, extract_symbols
from code_intel.db import get_db
from code_intel.lexical import search_lexical


def get_ram_usage_mb() -> float:
    """Sistem RAM kullanımını MB cinsinden döndürür."""
    return psutil.virtual_memory().used / (1024 * 1024)


def benchmark_code_intel(workspace: Path) -> Dict[str, Any]:
    """Code Intelligence microservice bileşenlerinin hızını ölçer."""
    print("\n🔍 Benchmarking Code Intelligence...")

    # 1. Lexical Search (ripgrep)
    t0 = time.perf_counter()
    lex_res = search_lexical("def ", workspace, max_results=30)
    t_lex = (time.perf_counter() - t0) * 1000

    # 2. Tree-sitter AST Map
    t0 = time.perf_counter()
    ast_res = build_repo_map(workspace, max_tokens=1500)
    t_ast = (time.perf_counter() - t0) * 1000

    # 3. SQLite FTS5 Index & Search
    db = get_db(workspace)
    t0 = time.perf_counter()
    fts_res = db.fts_search("agent", max_results=20)
    t_fts = (time.perf_counter() - t0) * 1000

    results = {
        "ripgrep_latency_ms": round(t_lex, 2),
        "ripgrep_matches": lex_res.get("count", 0),
        "ast_map_latency_ms": round(t_ast, 2),
        "ast_map_chars": len(ast_res),
        "fts5_search_latency_ms": round(t_fts, 2),
        "fts5_matches": len(fts_res),
    }

    print(f"  • ripgrep search:  {results['ripgrep_latency_ms']} ms ({results['ripgrep_matches']} matches)")
    print(f"  • AST repo map:    {results['ast_map_latency_ms']} ms ({results['ast_map_chars']} chars)")
    print(f"  • FTS5 search:     {results['fts5_search_latency_ms']} ms ({results['fts5_matches']} matches)")
    return results


def benchmark_llm_endpoint(
    base_url: str | None = None,
    model: str | None = None,
    test_prompt: str = "Write a Python function to check if a number is prime with type hints and docstring.",
) -> Dict[str, Any]:
    """LLM endpoint'inin TTFT ve tokens/sec değerlerini ölçer."""
    if base_url is None:
        base_url = os.getenv("POYRAZAI_BENCH_BASE_URL", "http://localhost:8080/v1")
    if model is None:
        model = os.getenv("POYRAZAI_BENCH_MODEL", "qwen3-coder-30b-a3b")
    print(f"\n🧠 Benchmarking LLM endpoint ({base_url})...")
    url = f"{base_url}/chat/completions"

    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": "You are a concise code assistant."},
            {"role": "user", "content": test_prompt},
        ],
        "temperature": 0.2,
        "max_tokens": 256,
        "stream": True,
    }

    headers = {"Content-Type": "application/json"}

    t_start = time.perf_counter()
    ttft = None
    token_count = 0
    full_text = ""

    try:
        response = requests.post(url, json=payload, headers=headers, stream=True, timeout=60)
        if response.status_code != 200:
            return {"error": f"HTTP {response.status_code}: {response.text}"}

        for line in response.iter_lines():
            if not line:
                continue
            line_str = line.decode("utf-8")
            if line_str.startswith("data: "):
                data_str = line_str[6:].strip()
                if data_str == "[DONE]":
                    break
                try:
                    chunk = json.loads(data_str)
                    delta = chunk["choices"][0]["delta"].get("content", "")
                    if delta:
                        if ttft is None:
                            ttft = (time.perf_counter() - t_start) * 1000
                        token_count += 1
                        full_text += delta
                except Exception:
                    pass

        t_total = time.perf_counter() - t_start
        gen_time = t_total - ((ttft or 0) / 1000)
        tok_per_sec = token_count / gen_time if gen_time > 0 else 0

        res = {
            "model": model,
            "tokens_generated": token_count,
            "total_time_sec": round(t_total, 2),
            "ttft_ms": round(ttft or 0, 2),
            "tokens_per_sec": round(tok_per_sec, 2),
        }
        print(f"  • TTFT (Time to First Token): {res['ttft_ms']} ms")
        print(f"  • Generation Speed:          {res['tokens_per_sec']} tokens/s")
        print(f"  • Total Tokens:               {res['tokens_generated']}")
        return res

    except Exception as e:
        print(f"  ❌ Endpoint unreachable or error: {e}")
        return {"error": str(e)}


def print_summary_report(code_intel_res: Dict[str, Any], llm_res: Dict[str, Any]):
    ram_mb = get_ram_usage_mb()
    print("\n" + "=" * 60)
    print(" 🚀 POYRAZAI LOCAL CODING AGENT BENCHMARK REPORT")
    print("=" * 60)
    print(f" System RAM Used:        {ram_mb:.1f} MB")
    print("-" * 60)
    print(" Code Search Latency:")
    print(f"   ripgrep (Lexical):     {code_intel_res.get('ripgrep_latency_ms', 'N/A')} ms")
    print(f"   tree-sitter (AST):     {code_intel_res.get('ast_map_latency_ms', 'N/A')} ms")
    print(f"   SQLite FTS5:           {code_intel_res.get('fts5_search_latency_ms', 'N/A')} ms")
    print("-" * 60)
    if "error" not in llm_res:
        print(" LLM Inference (llama.cpp):")
        print(f"   Model:                 {llm_res.get('model', 'N/A')}")
        print(f"   TTFT:                  {llm_res.get('ttft_ms', 'N/A')} ms")
        print(f"   Speed:                 {llm_res.get('tokens_per_sec', 'N/A')} tokens/sec")
    else:
        print(f" LLM Endpoint:            Offline / Not tested ({llm_res.get('error')})")
    print("=" * 60 + "\n")


if __name__ == "__main__":
    ci_results = benchmark_code_intel(ROOT)

    # Test llama.cpp endpoint (port 8080)
    llm_results = benchmark_llm_endpoint(os.getenv("POYRAZAI_BENCH_BASE_URL", "http://localhost:8080/v1"), os.getenv("POYRAZAI_BENCH_MODEL", "qwen3-coder-30b-a3b"))

    # Fallback: if llama.cpp not running, test Ollama if available
    if "error" in llm_results:
        print("Checking fallback Ollama endpoint (port 11434)...")
        llm_results = benchmark_llm_endpoint(os.getenv("POYRAZAI_BASE_URL", "http://localhost:11434") + "/v1", os.getenv("POYRAZAI_BRAIN_MODEL", "qwen2.5-coder:14b"))

    print_summary_report(ci_results, llm_results)
