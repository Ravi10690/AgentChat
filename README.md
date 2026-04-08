# 🤖 Agent Chatbot

A Claude Code-like agent chatbot — but in your browser. Built with **LangGraph** (graph-based agent) and **Chainlit** (chat UI).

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

## Quick Start (with uv — recommended)

### 1. Install uv (if you don't have it)

```bash
# macOS / Linux
curl -LsSf https://astral.sh/uv/install.sh | sh

# Windows (PowerShell)
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"

# Or via pip
pip install uv
```

### 2. Configure environment

```bash
cd agent-chatbot
cp .env.example .env
# Open .env and add your ANTHROPIC_API_KEY or OPENAI_API_KEY
```

### 3. Run — one command

```bash
# macOS / Linux
./run.sh

# Windows
run.bat
```

That's it — `uv` installs all dependencies into an isolated virtualenv and launches Chainlit at **http://localhost:8000**.

### Manual run (if you prefer)

```bash
cd agent-chatbot
uv sync                                   # install deps
uv run chainlit run app.py --port 8000   # start server
```

### With optional extras

```bash
# Add MCP connector support
uv sync --extra mcp

# Add SQLite persistent memory
uv sync --extra sqlite

# Everything
uv sync --extra all
```

---

## Commands

Type these in the chat:

| Command | Description |
|---|---|
| `/help` | Show all commands |
| `/mcp` | View MCP connector status and instructions |
| `/mcp-add <name> <command> [args]` | Connect an MCP server |
| `/mcp-remove <name>` | Disconnect an MCP server |
| `/tools` | List all available tools |
| `/permissions` | Show tools pre-approved for this session |
| `/revoke` | Revoke all session permissions |
| `/clear` | Start a new conversation (resets memory) |

---

## MCP Connectors

Connect any MCP-compatible server:

```bash
# GitHub
/mcp-add github npx @modelcontextprotocol/server-github

# Local filesystem
/mcp-add files npx @modelcontextprotocol/server-filesystem ~/Documents

# SQLite database
/mcp-add db uvx mcp-server-sqlite --db-path ~/mydb.sqlite

# Brave Search
/mcp-add brave npx @modelcontextprotocol/server-brave-search
```

When connected, a `skills/<name>/SKILL.md` is auto-generated documenting the connector's tools and usage patterns. The agent reads these files to understand when and how to use each connector.

---

## Tool Approval Flow

Every time the agent wants to run a tool, it pauses and shows you:

```
⏸️ Tool Approval Required

Tool: `write_file`
Arguments:
{
  "path": "/home/ravi/notes.txt",
  "content": "Hello world"
}

[ ✅ Approve ]  [ 🔐 Approve + Remember for Session ]  [ ❌ Deny ]
```

- **Approve** — run this one tool call
- **Approve + Remember** — auto-approve this tool for the rest of the session (no more prompts)
- **Deny** — block this tool call; agent continues without it

---

## Project Structure

```
agent-chatbot/
├── app.py                      # Chainlit entry point
├── agent/
│   ├── graph.py                # LangGraph StateGraph definition
│   ├── state.py                # Agent state schema
│   ├── tools/
│   │   ├── file_tools.py       # read/write/edit/delete/list
│   │   └── web_search.py       # DuckDuckGo / Tavily search
│   └── mcp/
│       ├── connector.py        # MCP server manager
│       └── skill_writer.py     # Auto-generates skill.md
├── skills/                     # Auto-generated connector docs
│   └── <connector-name>/
│       └── SKILL.md
├── mcp_config.json             # Saved connector configs
├── .chainlit/config.toml       # Chainlit settings
├── .env                        # Your API keys (not committed)
├── .env.example                # Template
└── requirements.txt
```

---

## Adding Production Persistence

By default, conversation memory is in-memory (lost on restart). For persistent memory across restarts, use SQLite:

```bash
pip install langgraph-checkpoint-sqlite
```

Then in `agent/graph.py`, replace:
```python
from langgraph.checkpoint.memory import MemorySaver
checkpointer = MemorySaver()
```
with:
```python
from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver
checkpointer = await AsyncSqliteSaver.from_conn_string("agent_memory.db").__aenter__()
```

---

## Supported LLM Providers

Set one of these in `.env`:

| Provider | Key | Default Model |
|---|---|---|
| Anthropic | `ANTHROPIC_API_KEY` | `claude-sonnet-4-5` |
| OpenAI | `OPENAI_API_KEY` | `gpt-4o` |
