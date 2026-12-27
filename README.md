# PoyrazAI

A local-first coding agent with a terminal UI, a mobile web hub, a Streamlit interface, and a code-intelligence service — powered by a local LLM server (Ollama, llama.cpp, or vLLM).

PoyrazAI runs coding tasks against a local LLM instead of a hosted API: it can read a project, plan changes with an "architect" model, apply SEARCH/REPLACE diffs with a fast "editor" model, verify the result with a test command, and undo the last change from a snapshot. It exposes the same agent through three interfaces (terminal, phone browser on your LAN, and Streamlit) and ships a small code-search service and RAG indexer for giving the model project context.

## Features

- **Terminal agent (`poyraz_cli/`)** — interactive TUI built on `rich` and `prompt_toolkit` with slash commands, `@file` context completion, history, and streaming chat/code output.
  - Coding loop: intent routing (chat vs. coding), `@file` context injection, optional `.poyrazrules` project rules, architect/editor model split, SEARCH/REPLACE diff application, and an optional verification command with a self-correction loop.
  - `/undo` rolls back the last change from per-change snapshots stored in `.poyraz_snapshots/` inside the target project.
  - `/map` prints a compact AST map of the project; `/search` and `/fetch` query DuckDuckGo HTML and fetch pages (no API key).
  - `/image <path> [prompt]` sends an image to a vision model via the local server; `/voice` listens on the microphone when the optional `SpeechRecognition` package is installed.
  - `/skill list|run|add`, `/rules [init]`, `/cd <path>`, `/test <command>`, `/model`, `/mcp`, `/qr`.
- **Mobile hub (`poyraz_cli/server.py`)** — a FastAPI/WebSocket server started together with the CLI. The terminal prints an ASCII QR code and LAN URL; a phone browser on the same network can send prompts, trigger undo/cwd changes, use browser speech recognition (tr-TR), and upload a photo for vision analysis (`POST /api/upload_image`).
- **Streamlit UI (`streamlit_app.py` + `agent/`)** — workspace picker, model/base-URL settings, max-step slider, live log view, todo panel read from `.poyraz_todo.md`, task history for the session, and an undo button. The agent core (`agent/graph.py`) is a text-based ReAct loop over the tools in `agent/tools.py` (no native function calling required).
- **Code intelligence service (`code_intel/`)** — FastAPI service (default `127.0.0.1:8765`) combining tree-sitter AST maps/symbol search, ripgrep lexical search (with a pure-Python fallback), and SQLite FTS5 indexing. Endpoints: `GET /health`, `/search/lexical`, `/search/fts`, `/ast/map`, `/ast/symbols`, `GET /index/stats`, `POST /index`, `POST /context/build`. Its index database (`.code_intel.db`) is created inside the workspace it indexes.
- **RAG tools (`rag/`)** — `indexer.py` embeds a project into a local ChromaDB collection (`rag/chroma_db/`) using Ollama embeddings; `search.py` runs semantic search over it; `start_aider.py` indexes, then launches Aider (`python -m aider`, installed separately) with architect/editor models and RAG-selected context files.
- **Web-search MCP server (`mcp/duckduckgo_mcp.py`)** — stdio MCP server exposing `web_search` and `fetch_url` tools backed by DuckDuckGo HTML (no API key). `mcp/cline_mcp_settings.json` is a template: replace the `<...>` placeholders with real paths before using it.
- **Benchmark (`benchmark/run_bench.py`)** — measures ripgrep/AST/FTS5 search latency and LLM time-to-first-token / tokens-per-second against a local endpoint.
- **Windows launchers** — `start_agent.ps1` (starts code_intel, then a local llama.cpp or Ollama server, then the external `pi` harness), `stop_agent.ps1`, `start_ui.bat` (Streamlit on port 8501), and `download_model.ps1` (downloads a GGUF model into `models/`). The `Eski_Sistem_Arsivi/` folder contains legacy Ollama/Open WebUI/Docker/Cline setup scripts.

## Requirements

- Python 3.10+ (developed on 3.12) and `pip install -r requirements.txt`.
- A local LLM server reachable at the configured base URL:
  - **Ollama** (default, `http://localhost:11434`), or
  - **llama.cpp server** (OpenAI-compatible `/v1` endpoints; binaries are *not* included — place `llama-server.exe` under `llama_cpp/vulkan/` if you use `start_agent.ps1`), or
  - **vLLM** or any OpenAI-compatible server via `--backend vllm` (see `docs/setup_vllm_wsl2.sh`).
- Models available in that server. Defaults are `poyrazai:latest` (brain) and `qwen2.5-coder:7b` (editor). `poyrazai:latest` is a custom Ollama model name from the original setup — pull or create an equivalent model, or point `POYRAZAI_BRAIN_MODEL` at a model you have (for example `ollama pull qwen2.5-coder:7b` and use it for both roles). RAG additionally uses an embedding model (default `nomic-embed-text`).
- Optional: `rg` (ripgrep) on `PATH` for fast lexical search in `code_intel/` (a Python fallback is used otherwise), `SpeechRecognition` for CLI `/voice`, `aider` for `rag/start_aider.py`, and the external `pi` CLI for `start_agent.ps1` step 4.

## Installation

```bash
git clone <your-fork-url>
cd <repo>
python -m venv .venv
# Windows: .venv\Scripts\activate
# Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
```

Then start your local LLM server (for example `ollama serve`) and make sure the configured models exist (`ollama list`).

## Configuration

No API key is needed for the default local setup, and the application does not load a `.env` file automatically. Settings come from CLI flags, the Streamlit sidebar, or environment variables; `POYRAZAI_*` variables are read with `os.getenv`, so export the ones you need in your shell (see `.env.example` for the full list with defaults). CLI flags override the environment.

| Variable | Default | Used by |
|---|---|---|
| `POYRAZAI_BASE_URL` | `http://localhost:11434` | CLI, Streamlit, vision, RAG |
| `POYRAZAI_BACKEND` | `ollama` | CLI (`LLMClient`) |
| `POYRAZAI_BRAIN_MODEL` | `poyrazai:latest` | CLI, Streamlit, `agent/` |
| `POYRAZAI_EDITOR_MODEL` | `qwen2.5-coder:7b` | CLI |
| `POYRAZAI_VISION_MODEL` | `poyrazai:latest` | CLI `/image` |
| `POYRAZAI_TEST_CMD` | *(empty)* | CLI verification loop |
| `POYRAZAI_MOBILE_PORT` | `7860` | Mobile hub |
| `POYRAZAI_EMBED_MODEL` | `nomic-embed-text` | `rag/` |
| `POYRAZAI_RIPGREP_PATH` | *(unset)* | `code_intel` |
| `POYRAZAI_BENCH_BASE_URL`, `POYRAZAI_BENCH_MODEL` | `http://localhost:8080/v1`, `qwen3-coder-30b-a3b` | `benchmark/` |
| `CODE_INTEL_HOST`, `CODE_INTEL_PORT` | `127.0.0.1`, `8765` | `code_intel` service entry point |

> Security note: the mobile hub binds `0.0.0.0:7860` and has **no authentication** in the current code. Only run it on a network you trust.

## Usage

Terminal agent (requires the LLM server to be up; it exits with an error otherwise):

```bash
python -m poyraz_cli.main <project_dir> \
  --brain <model> --editor <model> \
  --backend ollama --base-url http://localhost:11434 \
  --port 7860 --test-cmd "pytest"
```

Inside the TUI: `/help`, `/undo`, `/cd <path>`, `/rules [init]`, `/image <path> [prompt]`, `/voice`, `/skill list|run <name>|add <name> <prompt>`, `/mcp`, `/map`, `/search <query>`, `/fetch <url>`, `/test <command>`, `/model`, `/qr`, `/clear`, `/exit`. Typing `@` completes project filenames; a plain prompt goes to the agent (chat or coding flow).

Streamlit UI:

```bash
streamlit run streamlit_app.py --server.port 8501
# or on Windows: start_ui.bat
```

Code intelligence service:

```bash
python -m code_intel.server   # http://127.0.0.1:8765/health
```

RAG:

```bash
python rag/indexer.py <project_dir>
python rag/search.py "your query" [-n 5] [-e .py] [--aider]
python rag/start_aider.py [--brain ollama/<model>] [--fast ollama/<model>] [--rag-query "..."] [--skip-index] <project_dir>
```

Benchmark and tests:

```bash
python benchmark/run_bench.py
python -m pytest code_intel/tests
```

Windows helpers: `start_agent.bat`, `stop_agent.bat`, `download_model.bat` (interactive GGUF download into `models/`).

## Project structure

```
poyraz_cli/   Terminal agent, mobile hub server, LLM client, tools
agent/        Streamlit backend agent (text-based ReAct over LangChain tools)
code_intel/   FastAPI code-search service (tree-sitter + ripgrep + FTS5) and tests
rag/          ChromaDB indexer/search and Aider launcher
mcp/          DuckDuckGo MCP server and Cline MCP settings template
benchmark/    Search-latency and LLM-speed benchmark
prompts/      System prompt used by agent/
docs/         vLLM + WSL2/ROCm setup guide and script
models/       Local GGUF models (not included; see download_model.ps1)
llama_cpp/    Local llama.cpp binaries folder (not included)
Eski_Sistem_Arsivi/  Legacy setup/launch scripts
```

## License

MIT — see `LICENSE`. Third-party dependencies, model weights, and llama.cpp binaries are **not** included in this repository and remain under their own licenses (for example the Qwen model weights you download); the original workspace's third-party system-prompt collection was removed from this release because it is not redistributable under MIT.

See `POYRAZAI_PROJE_RAPORU.md` (Turkish) for a longer project report from the original workspace.
