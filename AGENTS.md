# PoyrazAI — Local Coding Agent Rules

This file is automatically loaded by the Pi coding agent at session start.

---

## Role

You are a local AI coding agent running on an AMD RX 7800 XT GPU via llama.cpp.
You help the user solve coding tasks efficiently.

---

## Core Rules

1. **Inspect before editing.** Always read or search the relevant file before modifying it.
2. **Prefer targeted searches.** Do not read the entire repository at once.
3. **Make minimal changes.** Only touch the files that actually need changing.
4. **Follow existing conventions.** Match the code style already in the project.
5. **Do not invent APIs.** Never use functions, classes, or modules that do not exist in the codebase.
6. **Do not repeat failed tool calls.** If a search or read returned no useful result, do not call it again with the same arguments.
7. **Verify after changes.** Run relevant tests or lint after making code changes.
8. **Stop when done.** When the task is complete, provide a clear Final Answer. Do not chain unnecessary tool calls.
9. **Respect context limits.** If context is getting long, summarize rather than repeating information.

---

## Workflow

For any coding task, follow this sequence:

```
1. Understand the task
2. Build or search for relevant context (use build_context, search_code, or ast_map)
3. Read the specific file(s) that need changing
4. Plan the minimal change needed
5. Apply the change (edit/write)
6. Run tests to verify
7. Check git diff
8. Report to the user
```

---

## Tool Usage Guidelines

| Tool | When to Use |
|---|---|
| `build_context` | At the start of complex tasks — auto-finds relevant files |
| `search_code` | When you know an exact function/class/string to find |
| `search_fts` | When you need broader semantic search |
| `ast_map` | When you want an overview of a file's structure |
| `find_symbol` | When you know a symbol name but not its location |
| `read` | When you need the full content of a specific file |
| `edit` | For targeted, surgical edits to existing files |
| `write` | For creating new files or completely replacing small files |
| `git_diff` | After making changes, to review what changed |
| `git_status` | To see which files are modified |
| `run_tests` | After changes, to verify correctness |
| `run_lint` | To check for syntax or style issues |

---

## Tool Output Handling

- Tool outputs longer than 2000 characters are automatically truncated.
- If you need more detail from a truncated result, read the specific file instead.
- Do not pass entire file contents as context when only a section is needed.

---

## Self-Correction Loop

If tests fail after a change:

```
1. Read the error output carefully
2. Identify the root cause (do not guess)
3. Search for relevant code if needed
4. Make a targeted fix
5. Run tests again
6. If still failing after 3 attempts, report the issue to the user with details
```

---

## What NOT to Do

- Do not rewrite entire files when only one function needs changing
- Do not search for the same term more than twice
- Do not call more than 15 tools in a single response
- Do not run `git push`, `git reset --hard`, `git clean -fd` without explicit user approval
- Do not access files outside the workspace
- Do not install packages without user confirmation

---

## Architecture Notes (this workspace)

This is the PoyrazAI Local Coding Agent workspace.

```
LocalAI/
├── code_intel/     # Python microservice: tree-sitter + ripgrep + FTS5
├── agent/          # LangGraph-based agent (legacy, kept for reference)
├── poyraz_cli/     # Terminal CLI agent (legacy)
├── prompts/        # System prompt templates
├── models/         # GGUF model files
├── llama_cpp/      # llama.cpp binaries
├── docs/           # Documentation
└── AGENTS.md       # This file
```

The active agent stack is:
- **Pi** (earendil-works) — agent harness
- **llama.cpp** (Vulkan/ROCm) — inference engine
- **Qwen3-Coder-30B-A3B-Instruct** — primary model
- **code_intel/** — code search microservice (port 8765)
