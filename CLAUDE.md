# CLAUDE.md — Agent Chatbot

## Project Overview

LangGraph-powered AI agent chatbot with a custom React UI.  
**Backend entry point:** `uvicorn server.main:app --reload --port 8000`  
**Frontend entry point:** `cd frontend && npm run dev`  
**Quick start:** `./run.sh`  
Stack: Python 3.13 · FastAPI · React 18 · Vite · Tailwind CSS · LangGraph · LangChain · uv

## Running the App

```bash
./run.sh          # installs uv, syncs deps, starts both backend and frontend
# or separately:
uv run uvicorn server.main:app --reload --port 8000
cd frontend && npm run dev
```

## Key Rules

- **Always read `ARCHITECTURE.md` first** before making any code changes.
- **Update `ARCHITECTURE.md`** after every code change (structure, commands, env vars, graph topology, file sizes).
- **300-line limit** — every file must stay under 300 lines. Split into new modules if needed.
- No UI imports inside `agent/` — keep UI and core logic strictly separated.

## Project Structure

- `server/` — FastAPI backend (REST API + SSE streaming)
- `frontend/` — React 18 + Vite + Tailwind CSS UI
- `agent/` — Core agent logic (LangGraph graph, tools, MCP connectors)
- `agent/tools/` — File tools + web search
- `agent/mcp/` — MCP server connector + skill writer

## Dependencies

Managed with `uv`. To add a package:
```bash
uv add <package>
```

## Environment Variables

Copy `.env.example` to `.env` and fill in secrets. Key vars:
- `OPENAI_API_KEY` / `OPENAI_MODEL` (default: `gpt-4o`)
- `OLLAMA_API_KEY` — Ollama cloud provider
- `TAVILY_API_KEY` — web search fallback
- `CONTEXT_TOKEN_LIMIT` / `AUTO_COMPACT_THRESHOLD`

<!-- code-review-graph MCP tools -->
## MCP Tools: code-review-graph

**IMPORTANT: This project has a knowledge graph. ALWAYS use the
code-review-graph MCP tools BEFORE using Grep/Glob/Read to explore
the codebase.** The graph is faster, cheaper (fewer tokens), and gives
you structural context (callers, dependents, test coverage) that file
scanning cannot.

### When to use graph tools FIRST

- **Exploring code**: `semantic_search_nodes` or `query_graph` instead of Grep
- **Understanding impact**: `get_impact_radius` instead of manually tracing imports
- **Code review**: `detect_changes` + `get_review_context` instead of reading entire files
- **Finding relationships**: `query_graph` with callers_of/callees_of/imports_of/tests_for
- **Architecture questions**: `get_architecture_overview` + `list_communities`

Fall back to Grep/Glob/Read **only** when the graph doesn't cover what you need.

### Key Tools

| Tool | Use when |
|------|----------|
| `detect_changes` | Reviewing code changes — gives risk-scored analysis |
| `get_review_context` | Need source snippets for review — token-efficient |
| `get_impact_radius` | Understanding blast radius of a change |
| `get_affected_flows` | Finding which execution paths are impacted |
| `query_graph` | Tracing callers, callees, imports, tests, dependencies |
| `semantic_search_nodes` | Finding functions/classes by name or keyword |
| `get_architecture_overview` | Understanding high-level codebase structure |
| `refactor_tool` | Planning renames, finding dead code |

### Workflow

1. The graph auto-updates on file changes (via hooks).
2. Use `detect_changes` for code review.
3. Use `get_affected_flows` to understand impact.
4. Use `query_graph` pattern="tests_for" to check coverage.
