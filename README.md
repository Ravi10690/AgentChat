# Agent Chatbot

A Claude-like agent chatbot in your browser. Built with **LangGraph** (graph-based agent), **FastAPI** (backend), and **React** (custom UI).

## Features

| Feature | Details |
|---|---|
| 📄 File tools | Read, write, edit (with diff), delete, list directory |
| 🔍 Web search | DuckDuckGo (no API key) or Tavily |
| 🔌 MCP connectors | GitHub, Slack, databases, filesystem, and any MCP server |
| 🧠 Memory | Persistent per-session conversation history via LangGraph checkpointing |
| ⏸️ Tool approval | Every tool call requires your approval before running |
| 🔐 Session permissions | Grant a tool permission for the whole session (no more popups) |
| 📝 Auto skill.md | MCP connectors auto-document themselves |

---

## Quick Start

### 1. Install uv (if you don't have it)

```bash
# macOS / Linux
curl -LsSf https://astral.sh/uv/install.sh | sh
```

### 2. Configure environment

```bash
cd agent-chatbot
cp .env.example .env
# Open .env and add your OPENAI_API_KEY or OLLAMA_API_KEY
```

### 3. Run

```bash
./run.sh
```

This installs all dependencies and starts:
- **Backend** at http://localhost:8000
- **Frontend** at http://localhost:5173 ← open this in your browser

### Manual run

```bash
# Terminal 1 — backend
uv sync
uv run uvicorn server.main:app --reload --port 8000

# Terminal 2 — frontend
cd frontend
npm install
npm run dev
```

---

## MCP Connectors

Connect any MCP-compatible server via **Settings → MCP Connectors → Add Connector**.

Popular connectors:

| Name | Command | Args |
|---|---|---|
| github | npx | @modelcontextprotocol/server-github |
| filesystem | npx | @modelcontextprotocol/server-filesystem ~/Documents |
| brave-search | npx | @modelcontextprotocol/server-brave-search |

When connected, a `skills/<name>/SKILL.md` is auto-generated documenting the connector's tools. The agent reads these to understand how to use each connector.

---

## Tool Approval Flow

Every time the agent wants to run a tool, it pauses and shows you:

```
⏸️ Tool Approval Required

Tool: write_file
Arguments: { "path": "/home/user/notes.txt", "content": "Hello" }

[ ✅ Approve ]  [ 🔐 Approve + Remember ]  [ ❌ Deny ]
```

- **Approve** — run this one tool call
- **Approve + Remember** — auto-approve this tool for the rest of the session
- **Deny** — block this tool call; agent continues without it

---

## Supported LLM Providers

Set one of these in `.env`:

| Provider | Env var | Default model |
|---|---|---|
| OpenAI | `OPENAI_API_KEY` | `gpt-4o` (set `OPENAI_MODEL` to override) |
| Ollama (cloud) | `OLLAMA_API_KEY` | `glm-5.1:cloud` |

---

## Project Structure

```
agent-chatbot/
├── server/          # FastAPI backend (REST API + SSE streaming)
├── frontend/        # React 18 + Vite + Tailwind CSS UI
├── agent/           # Core LangGraph agent (no UI dependency)
│   ├── graph.py     # LangGraph StateGraph definition
│   ├── tools/       # file_tools + web_search
│   └── mcp/         # MCP server connector + skill writer
├── skills/          # Auto-generated MCP connector docs
├── mcp_config.json  # Saved connector configs
├── .env             # API keys (not committed)
└── run.sh           # Quick-start script
```
