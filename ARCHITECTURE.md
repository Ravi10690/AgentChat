# Agent Chatbot — Architecture & Code Structure

> **Keep this file up to date.** Whenever code is added, moved, or removed,
> update the relevant section here before finishing the task.

---

## Overview

A LangGraph-powered AI agent chatbot with a custom Claude-like React UI.  
The agent can read/write files, search the web, connect to MCP servers, and
ask the user to approve every tool call before executing it.

**Stack:** Python 3.13 · FastAPI · React 18 · Vite · Tailwind CSS · LangGraph · LangChain · SQLite · uv

**Entry point (backend):** `uvicorn server.main:app --reload --port 8000`  
**Entry point (frontend):** `cd frontend && npm run dev`  
**Quick start:** `./run.sh`

---

## Directory Structure

```
agent-chatbot/
│
├── server/                   # FastAPI backend
│   ├── __init__.py
│   ├── main.py               # FastAPI app, CORS, lifespan, static serving
│   ├── database.py           # SQLite conversation metadata + connector_tokens (aiosqlite)
│   ├── graph_manager.py      # LLM + LangGraph singletons
│   ├── llm_factory.py        # create_llm() — builds LLM from env vars
│   ├── models.py             # Pydantic request/response models
│   ├── chat.py               # SSE streaming: /conversations/{id}/message + /resume
│   ├── conversations.py      # Conversation CRUD + message history + token ops
│   ├── mcp_api.py            # MCP add/remove/list endpoints
│   ├── tools_api.py          # Tools listing endpoint
│   ├── connector_catalog.py  # Static catalog of all available connectors (5 entries)
│   ├── connector_store.py    # OAuth token CRUD + Google token refresh (aiosqlite)
│   └── connectors_api.py     # Connectors list/auth/callback/disconnect endpoints
│
├── frontend/                 # React 18 + Vite + Tailwind CSS UI
│   ├── package.json
│   ├── vite.config.ts        # Proxies /api → localhost:8000
│   ├── tailwind.config.js
│   ├── index.html
│   └── src/
│       ├── main.tsx
│       ├── App.tsx           # Root: Sidebar + ChatArea + SettingsModal + EmptyState
│       ├── index.css         # Tailwind + Google Fonts (Outfit, JetBrains Mono)
│       ├── api/
│       │   ├── client.ts     # All API calls (fetch wrapper)
│       │   └── types.ts      # TypeScript interfaces
│       ├── store/
│       │   └── store.ts      # Zustand global state (conversations, settings, streaming)
│       ├── hooks/
│       │   ├── useChat.ts    # SSE streaming hook (send/resume)
│       │   └── useSlashCommands.ts  # Slash command definitions + REST dispatch
│       ├── utils/
│       │   └── nanoid.ts     # Minimal random ID generator
│       └── components/
│           ├── Sidebar.tsx         # Date-grouped conv list + bottom nav (Connectors, Settings)
│           ├── ChatArea.tsx        # Message list + scroll + tool approval
│           ├── ChatHeader.tsx      # Title + token % + quick-access settings buttons
│           ├── Message.tsx         # User/assistant/system message bubbles with inline markdown
│           ├── InputBar.tsx        # Textarea + send button + slash command popup
│           ├── SlashCommandMenu.tsx # Slash command popup (filtered list + keyboard nav)
│           ├── ToolCallCard.tsx    # Inline tool-use step (running → done/error, expandable)
│           ├── ToolApprovalCard.tsx # Approve / Approve+Remember / Deny
│           ├── ConnectorsTab.tsx   # Connector catalog UI (OAuth + npm cards with status)
│           └── SettingsModal.tsx   # Unified settings modal: General, Models, Connectors, MCP, Tools, Permissions
│
├── agent/                    # Core agent logic — no UI dependency
│   ├── __init__.py
│   ├── graph.py              # LangGraph graph definition + SYSTEM_PROMPT
│   ├── state.py              # AgentState TypedDict
│   ├── tokens.py             # Token counting (tiktoken) + compact_messages()
│   ├── logger.py             # Rotating file + coloured console logger
│   ├── tools/
│   │   ├── __init__.py
│   │   ├── file_tools.py     # read/write/edit/delete/list_directory tools
│   │   └── web_search.py     # web_search tool (DuckDuckGo + Tavily fallback)
│   └── mcp/
│       ├── __init__.py
│       ├── connector.py      # MCPConnectorManager — load/connect/disconnect servers
│       └── skill_writer.py   # Auto-generates skills/<name>/SKILL.md per connector
│
├── mcp_servers/              # Custom Python MCP servers
│   └── gmail/
│       ├── __main__.py       # Entry point: uv run python -m mcp_servers.gmail
│       ├── server.py         # FastMCP server: list_emails, get_email, search_emails, send_email, list_labels
│       └── auth.py           # Token read/refresh from chatbot.db connector_tokens table
│
├── skills/                   # Auto-generated — one subfolder per MCP connector
│   └── <name>/
│       └── SKILL.md          # Tool docs injected into agent system prompt
│
├── logs/
│   └── agent.log             # Rotating log (5 MB × 3 files, always DEBUG level)
│
├── mcp_config.json           # Persisted MCP server configs (auto-managed)
├── .env                      # Secrets — API keys (never commit)
├── .env.example              # Template for .env
├── pyproject.toml            # Project metadata & dependencies (uv)
├── uv.lock                   # Locked dependency tree
└── run.sh                    # Quick-start script (installs uv, syncs deps, runs both servers)
```

---

## Layer Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                REACT FRONTEND  (frontend/src/)                  │
│  Sidebar · ChatArea · ChatHeader · Message · ToolCallCard        │
│  ToolApprovalCard · SettingsModal (tabs: General/MCP/Tools/Perms)│
│                   Zustand store · useChat hook                  │
└────────────────────────┬────────────────────────────────────────┘
                         │  fetch / SSE
┌────────────────────────▼────────────────────────────────────────┐
│                FASTAPI BACKEND  (server/)                       │
│  chat.py · conversations.py · mcp_api.py · tools_api.py        │
│  database.py (SQLite metadata) · graph_manager.py              │
└─────────────┬───────────────────────┬───────────────────────────┘
              │                       │
   ┌──────────▼──────────┐  ┌────────▼────────────────┐
   │  LangGraph Agent    │  │   MCP Manager           │
   │  (agent/graph.py)   │  │  (agent/mcp/connector)  │
   │                     │  │                         │
   │  llm_node           │  │  connect / disconnect   │
   │  approval_node      │  │  load tools             │
   │  tool_node          │  │  generate SKILL.md      │
   │  MemorySaver        │  │                         │
   └──────┬──────────────┘  └─────────────────────────┘
          │
     ┌────┴──────────┬────────────────┐
     │               │                │
 FILE_TOOLS      WEB_TOOLS       MCP_TOOLS
 (file_tools.py) (web_search.py) (dynamic)
```

---

## Data Flow — Chat Message

```
User types message in React InputBar
      │
      ▼
useChat.sendMessage()                   frontend/hooks/useChat.ts
      │
      ├─ appendMessage (user)
      ├─ POST /api/conversations/{id}/message
      │
      └─ SSE stream drain
               │
          event: token       ──► append text to streaming assistant message
          event: tool_start  ──► add running ToolCallCard
          event: tool_end    ──► update ToolCallCard to done/error
          event: tool_approval ─► show ToolApprovalCard (pauses stream)
          event: done        ──► mark message complete
               │
               ▼
         User clicks Approve/Deny
               │
         useChat.resumeAfterApproval()
               │
         POST /api/conversations/{id}/resume
               │
         SSE stream continues
```

---

## LangGraph Agent Graph

```
         ┌─────────┐
 START ──►  llm    │
         └────┬────┘
              │
    ┌─────────▼──────────┐
    │  should_use_tools? │
    └─────────┬──────────┘
              │
       ┌──────┴──────┐
       │             │
    tools?         no tools
       │             │
       ▼             ▼
  ┌──────────┐     END
  │ approval │  (human-in-the-loop via interrupt())
  └─────┬────┘
        │
  ┌─────▼──────────────┐
  │ route_after_approval│
  └──┬──────────────┬───┘
     │              │
  approved        all denied
     │              │
     ▼              ▼
  ┌──────┐        llm
  │ tools│
  └──┬───┘
     │
     └──► llm (loop)
```

**Checkpointer:** `MemorySaver` (in-process, per `thread_id`).  
Replace with `SqliteSaver` for persistence across restarts.

---

## Module Responsibilities (SOLID)

| Module | Single Responsibility | Key Exports |
|---|---|---|
| `server/main.py` | FastAPI app entry point | `app` |
| `server/database.py` | SQLite conversation metadata | `init_db()`, `get_db()` |
| `server/llm_factory.py` | LLM construction from env vars | `create_llm()` |
| `server/graph_manager.py` | LLM + graph singletons | `get_graph()`, `get_llm()`, `invalidate_graph()` |
| `server/models.py` | Pydantic request/response models | various models |
| `server/chat.py` | SSE streaming endpoints | `/message`, `/resume` |
| `server/conversations.py` | Conversation CRUD + tokens | CRUD endpoints |
| `server/mcp_api.py` | MCP server management | add/remove/list |
| `server/tools_api.py` | Tools listing | `GET /api/tools` |
| `server/connector_catalog.py` | Static connector definitions | `CATALOG`, `CATALOG_BY_NAME` |
| `server/connector_store.py` | OAuth token CRUD + refresh | `save_tokens()`, `get_tokens()`, `refresh_if_needed()` |
| `server/connectors_api.py` | Connector list/auth/callback/disconnect | `/connectors/*` endpoints |
| `agent/graph.py` | LangGraph graph definition | `build_graph()`, `mcp_manager`, `SYSTEM_PROMPT` |
| `agent/state.py` | Graph state schema | `AgentState` |
| `agent/tokens.py` | Token counting + compaction | `count_tokens()`, `compact_messages()`, `token_stats()` |
| `agent/logger.py` | Logging setup | `get_logger()` |
| `agent/tools/file_tools.py` | File operation tools | `FILE_TOOLS` list |
| `agent/tools/web_search.py` | Web search tool | `WEB_TOOLS` list |
| `agent/mcp/connector.py` | MCP server lifecycle | `MCPConnectorManager` |
| `agent/mcp/skill_writer.py` | SKILL.md generation | `SkillWriter` |
| `frontend/src/components/SlashCommandMenu.tsx` | Slash command popup (pre-filtered list, keyboard nav) | `SlashCommandMenu` |
| `frontend/src/hooks/useSlashCommands.ts` | Slash command definitions + REST dispatch | `useSlashCommands`, `COMMANDS` |

---

## Environment Variables

| Variable | Default | Purpose |
|---|---|---|
| `OPENAI_API_KEY` | — | OpenAI provider |
| `OPENAI_MODEL` | `gpt-4o` | OpenAI model name |
| `OLLAMA_API_KEY` | — | Ollama cloud provider |
| `ANTHROPIC_API_KEY` | — | Anthropic provider |
| `TAVILY_API_KEY` | — | Tavily web search fallback |
| `CONTEXT_TOKEN_LIMIT` | `128000` | Max tokens before auto-compact |
| `AUTO_COMPACT_THRESHOLD` | `80` | % usage that triggers auto-compact |
| `LOG_LEVEL` | `INFO` | Console log level |
| `GMAIL_CLIENT_ID` | — | Google OAuth client ID for Gmail connector |
| `GMAIL_CLIENT_SECRET` | — | Google OAuth client secret for Gmail connector |
| `GOOGLE_CALENDAR_CLIENT_ID` | — | Google OAuth client ID for Calendar connector |
| `GOOGLE_CALENDAR_CLIENT_SECRET` | — | Google OAuth client secret for Calendar connector |

---

## REST API Endpoints (FastAPI)

| Method | Path | Purpose |
|---|---|---|
| `GET` | `/api/conversations` | List all conversations |
| `POST` | `/api/conversations` | Create new conversation |
| `PATCH` | `/api/conversations/{id}/title` | Rename |
| `DELETE` | `/api/conversations/{id}` | Delete |
| `GET` | `/api/conversations/{id}/messages` | Full message history from LangGraph state |
| `GET` | `/api/conversations/{id}/tokens` | Token usage stats |
| `POST` | `/api/conversations/{id}/compact` | Manually compact context |
| `GET` | `/api/conversations/{id}/permissions` | Session tool permissions |
| `DELETE` | `/api/conversations/{id}/permissions/{tool}` | Revoke a permission |
| `POST` | `/api/conversations/{id}/message` | Send message → SSE stream |
| `POST` | `/api/conversations/{id}/resume` | Resume after tool approval → SSE stream |
| `GET` | `/api/mcp/servers` | List MCP servers |
| `POST` | `/api/mcp/servers` | Add MCP server |
| `DELETE` | `/api/mcp/servers/{name}` | Remove MCP server |
| `GET` | `/api/tools` | List all available tools |
| `GET` | `/api/connectors` | List connector catalog + live status |
| `GET` | `/api/connectors/{name}/auth` | Get OAuth URL to open in browser |
| `GET` | `/api/connectors/{name}/callback` | OAuth callback (called by Google) |
| `DELETE` | `/api/connectors/{name}` | Disconnect connector + remove tokens |

---

## MCP Connector Lifecycle

```
Settings → MCP Connectors → Add Connector form
         │
         ▼
POST /api/mcp/servers
         │
         ▼
MCPConnectorManager.connect_server()     agent/mcp/connector.py
         │
         ├─ load tools via MultiServerMCPClient (langchain-mcp-adapters)
         ├─ prefix tool names: github_*
         ├─ save config → mcp_config.json
         └─ SkillWriter.generate_skill() → skills/github/SKILL.md
                  │
                  ▼
         invalidate_graph()               server/graph_manager.py
                  │
                  ▼
         next message → get_graph() rebuilds with new tools
```

On startup, `MCPConnectorManager.load_saved_servers()` replays all entries
in `mcp_config.json` automatically.

---

## File Size Reference

| File | Lines |
|---|---|
| `server/main.py` | ~80 |
| `server/database.py` | ~60 |
| `server/llm_factory.py` | 46 |
| `server/graph_manager.py` | 42 |
| `server/models.py` | ~40 |
| `server/chat.py` | ~120 |
| `server/conversations.py` | ~150 |
| `server/mcp_api.py` | ~60 |
| `server/tools_api.py` | ~30 |
| `agent/graph.py` | 240 |
| `agent/state.py` | 21 |
| `agent/tokens.py` | 203 |
| `agent/logger.py` | 88 |
| `agent/tools/file_tools.py` | 233 |
| `agent/tools/web_search.py` | 68 |
| `agent/mcp/connector.py` | 209 |
| `agent/mcp/skill_writer.py` | 149 |
| `server/connector_catalog.py` | ~75 |
| `server/connector_store.py` | ~90 |
| `server/connectors_api.py` | ~130 |
| `frontend/src/components/ConnectorsTab.tsx` | ~185 |
| `frontend/src/components/InputBar.tsx` | ~170 |
| `frontend/src/components/Message.tsx` | ~145 |
| `frontend/src/components/SlashCommandMenu.tsx` | ~40 |
| `frontend/src/hooks/useSlashCommands.ts` | ~100 |
| `mcp_servers/gmail/server.py` | ~170 |
| `mcp_servers/gmail/auth.py` | ~65 |

All files are under the **300-line limit**.

---

## How to Update This File

Update `ARCHITECTURE.md` whenever you:
- Add, rename, or delete a file or module
- Move a function between modules
- Add a new tool or MCP server
- Change the graph topology
- Add or remove an environment variable

Sections to update depend on what changed:
- New file → Directory Structure + Module Responsibilities + File Size Reference
- New env var → Environment Variables table
- Graph change → LangGraph Agent Graph diagram + Data Flow
