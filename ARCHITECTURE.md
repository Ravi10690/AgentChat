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
│   ├── api/                  # API route modules
│   │   ├── chat.py           # SSE streaming: /conversations/{id}/message + /resume
│   │   ├── conversations.py  # Conversation CRUD + message history + token ops
│   │   ├── connectors.py     # Connectors list/auth/callback/disconnect + custom connector generalization
│   │   ├── custom_connectors.py  # Helper: slugify, OAuth URL gen, create/callback logic for custom connectors
│   │   ├── mcp.py            # MCP add/remove/list endpoints
│   │   ├── models.py         # Pydantic request/response models
│   │   └── tools.py          # Tools listing endpoint
│   ├── core/                 # Core utilities
│   │   ├── database.py       # SQLite: conversations + connector_tokens + custom_connectors table (aiosqlite)
│   │   ├── graph_manager.py  # LLM + LangGraph singletons
│   │   └── llm_factory.py    # create_llm() — builds LLM from env vars
│   └── connectors/           # Connector modules
│       ├── catalog.py        # Static catalog of built-in connectors (OAuth, npm, remote)
│       ├── oauth.py          # Generic OAuth2 + PKCE helpers (no provider constants)
│       ├── discovery.py      # OAuth metadata discovery + RFC 7591 Dynamic Client Registration
│       ├── custom_store.py   # CRUD for custom_connectors table
│       └── store.py          # OAuth token CRUD + endpoint-driven token refresh
│
├── frontend/                 # React 18 + Vite + Tailwind CSS UI
│   ├── package.json
│   ├── vite.config.ts        # Proxies /api → localhost:8000
│   ├── tailwind.config.js
│   ├── index.html
│   └── src/
│       ├── main.tsx
│       ├── App.tsx           # Root: Sidebar + ChatArea + SettingsModal + EmptyState
│       ├── index.css         # Tailwind + "Command Deck" design system (Hanken Grotesk + JetBrains Mono, grid/scan atmosphere, phosphor tokens)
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
│           ├── Message.tsx         # User/assistant/system bubbles; edit (user) + regenerate (assistant) actions
│           ├── Markdown.tsx        # GFM markdown renderer (react-markdown + remark-gfm + rehype-highlight), lazy-loaded; code blocks stay dark
│           ├── CopyButton.tsx      # Clipboard copy with copied-state flash (messages + code blocks)
│           ├── InputBar.tsx        # Textarea + send button + slash command popup
│           ├── SlashCommandMenu.tsx # Slash command popup (filtered list + keyboard nav)
│           ├── ToolCallCard.tsx    # Inline tool-use step (running → done/error, expandable)
│           ├── ToolApprovalCard.tsx # Approve / Approve+Remember / Deny
│           ├── ConnectorsTab.tsx   # Thin connector catalog list (refactored: uses ConnectorCard)
│           ├── ConnectorCard.tsx   # Per-connector card (OAuth + npm + remote + custom)
│           ├── AddCustomConnector.tsx  # Form for custom OAuth connector (hybrid: auto-discovery + manual fallback)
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
│   │   ├── web_search.py     # web_search tool (DuckDuckGo + Tavily fallback)
│   │   ├── jira_client.py    # Shared Jira REST v3 client (auth, request, ADF formatting)
│   │   ├── jira_tools.py     # Jira issue CRUD/search tools: search/create/update/delete issues
│   │   ├── jira_project_tools.py    # Jira project ("space") tools: list/get/create/delete project
│   │   └── jira_issue_edit_tools.py # Jira issue editing: user lookup, transitions, assignee, comments, links
│   └── mcp/
│       ├── __init__.py
│       ├── connector.py      # MCPConnectorManager — load/connect/disconnect servers
│       └── skill_writer.py   # Auto-generates skills/<name>/SKILL.md per connector
│
├── mcp_servers/              # Custom Python MCP servers
│   └── gmail/                # Gmail MCP server — 18 tools, grouped read/write/delete
│       ├── __main__.py       # Entry point: uv run python -m mcp_servers.gmail
│       ├── server.py         # FastMCP("gmail") — registers every tools_* module
│       ├── client.py         # Shared async httpx wrapper, MIME builder, body/attachment parsing, label name↔id resolution
│       ├── auth.py           # Token read/refresh from chatbot.db connector_tokens table
│       ├── tools_read.py     # READ tier: search_threads, get_thread, get_email, list_labels, list_drafts
│       ├── tools_write.py    # WRITE tier: send_email, reply_to_email, mark_read/unread, archive, star, set_label, trash_email
│       ├── tools_drafts.py   # create_draft, send_draft, delete_draft
│       └── tools_labels.py   # create_label, delete_label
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

## Frontend Design System — "Command Deck"

The UI is themed as an **agent-as-operator console**: mono chrome, prose in a
grotesk, amber phosphor with live-green/cyan telemetry.

- **Fonts:** `font-mono` = JetBrains Mono (all chrome, labels, code, telemetry);
  `font-sans` = Hanken Grotesk (message prose only).
- **Surfaces:** `void` `#08090b` · `deck-rail` (sidebar) · `deck-canvas` (chat) ·
  `deck-panel` / `deck-panel2` (cards) · `deck-line` hairlines.
- **Signal palette:** `amber` (brand/primary) · `live` (online/ok) · `cyan`
  (running/info) · `alert` (error/deny) · `viol` (remember). Legacy color
  aliases (`accent`, `chat-bg`, `modal-bg`, …) are repointed to deck values so
  untouched files (SettingsModal, Connectors/Models tabs) re-skin automatically.
- **Atmosphere (index.css):** fixed engineering-grid + vignette via `body::before/after`,
  a drifting `animate-scan` sweep in `App.tsx`, `.brackets` corner frames, `.led`
  status dots, `.scanlines` and `.deck-label` helpers.
- **Tailwind gotcha:** never build class names dynamically (`bg-${x}`) — JIT purges
  them. Use full literal strings or a lookup map (see `ToolCallCard.tsx`).
- Tokens live in `tailwind.config.js`; base classes/atmosphere in `src/index.css`.
- **Theming:** surfaces and the foreground "ink" are CSS variables (`--c-*`, `--fg`)
  that flip on `<html data-theme="light">`. Components use `text-fg`/`bg-fg`/`border-fg`
  (not `text-white`) so they re-skin automatically. Theme is in the Zustand store
  (persisted to `localStorage`), toggled in Settings → General, applied in `App.tsx`.
- **Responsive:** the sidebar is a static rail on `md+` and an off-canvas drawer
  (`sidebarOpen` store state) under `md`, with a backdrop + hamburger triggers
  (ChatHeader / Standby).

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

## Model Selection (provider + model are separate)

Provider and model name are **never concatenated**. The model name may itself
contain slashes/colons (`meta/llama-3.1-...`, `glm-5.1:cloud`), so combining them
would be ambiguous.

- **Request body** (`/message`, `/resume`): `{ "provider": "ollama", "model": "glm-5.1:cloud", ... }`
- **Factory:** `create_llm(provider, model)` (`server/core/llm_factory.py`)
- **Cache:** graphs/LLMs keyed by `(provider, model)` tuple (`server/core/graph_manager.py`)
- **Frontend:** selection is a `ModelRef = { provider, model }` (`config/models.ts`);
  catalogue `model.id` holds the **raw** model name, provider comes from the parent
  provider entry.
- **Catalogue persistence:** the provider/model list shown in the selector is stored
  **server-side** as `model_catalog.json` (repo root, git-ignored) via
  `GET`/`PUT /api/models` (`server/api/models.py` + `server/core/model_catalog.py`).
  The frontend hydrates it on startup (`hydrateProviders` in `store.ts`, called from
  `App.tsx`) and PUTs the whole list on every edit, so edits survive restarts and are
  shared across all browsers/ports hitting the backend. `config/models.ts` /
  `DEFAULT_PROVIDERS` are only the bootstrap defaults used until the file exists.
- **Tool-calling requirement:** the agent always `bind_tools(...)`, so every model in
  the catalogue must be a valid, tool-calling-capable model id for its provider.
  Models that don't support tool calling (or stale/removed ids) fail at inference —
  e.g. NVIDIA `*-nano-8b-v1` (no tool support) and `minimaxai/minimax-m3` hang, and
  deprecated ids like `*-ultra-253b-v1` return 404.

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
| `server/core/database.py` | SQLite metadata: conversations + connector_tokens + custom_connectors + oauth_states | `init_db()`, conversation CRUD, `save_oauth_state()`, `pop_oauth_state()` |
| `server/core/crypto.py` | Transparent Fernet encryption-at-rest for secrets (no-op without key) | `encrypt()`, `decrypt()` |
| `agent/tools/fs_policy.py` | Workspace sandbox for file tools (path allowlist) | `resolve_within()`, `allowed_roots()`, `PathNotAllowedError` |
| `server/core/llm_factory.py` | LLM construction from env vars | `create_llm()` |
| `server/core/graph_manager.py` | LLM + graph singletons | `get_graph()`, `get_llm()`, `invalidate_graph()` |
| `server/api/models.py` | Pydantic request/response models | various models |
| `server/api/chat.py` | SSE streaming endpoints | `/message`, `/resume` |
| `server/api/conversations.py` | Conversation CRUD + tokens | CRUD endpoints |
| `server/api/mcp.py` | MCP server management | add/remove/list |
| `server/api/tools.py` | Tools listing | `GET /api/tools` |
| `server/connectors/catalog.py` | Static connector definitions (oauth/npm/remote) | `CATALOG`, `CATALOG_BY_NAME` |
| `server/connectors/oauth.py` | Generic OAuth2 + PKCE helpers | `make_pkce()`, `build_auth_url()`, `exchange_code()`, `refresh_access_token()` |
| `server/connectors/discovery.py` | OAuth metadata discovery + RFC 7591 Dynamic Client Registration | `discover_oauth()` |
| `server/connectors/custom_store.py` | CRUD for custom_connectors table | `save_custom_connector()`, `get_custom_connector()`, `list_custom_connectors()`, `delete_custom_connector()` |
| `server/connectors/store.py` | OAuth token CRUD + endpoint-driven refresh | `save_tokens()`, `get_tokens()`, `refresh_if_needed()` |
| `server/api/connectors.py` | Connector list/auth/callback/disconnect (catalog + custom) | `/connectors/*` endpoints (generalized) |
| `server/api/custom_connectors.py` | Helper: custom connector logic (not a router) | `slugify()`, `make_pkce_auth_url()`, `create_custom_connector()`, `custom_oauth_callback()` |
| `agent/graph.py` | LangGraph graph definition | `build_graph()`, `mcp_manager`, `SYSTEM_PROMPT` |
| `agent/state.py` | Graph state schema | `AgentState` |
| `agent/tokens.py` | Token counting + compaction | `count_tokens()`, `compact_messages()`, `token_stats()` |
| `agent/logger.py` | Logging setup | `get_logger()` |
| `agent/tools/file_tools.py` | File operation tools | `FILE_TOOLS` list |
| `agent/tools/web_search.py` | Web search tool | `WEB_TOOLS` list |
| `agent/tools/jira_client.py` | Shared Jira REST v3 client (auth, request, ADF) | `jira_config()`, `jira_request()`, `jira_adf()` |
| `agent/tools/jira_tools.py` | Jira issue CRUD/search tools (REST v3, httpx Basic Auth) | `JIRA_TOOLS` list |
| `agent/tools/jira_project_tools.py` | Jira project ("space") tools: list/get/create/delete | `JIRA_PROJECT_TOOLS` list |
| `agent/tools/jira_issue_edit_tools.py` | Jira user lookup, transitions, assignee, comments, links | `JIRA_ISSUE_EDIT_TOOLS` list |
| `agent/mcp/connector.py` | MCP server lifecycle | `MCPConnectorManager` |
| `agent/mcp/skill_writer.py` | SKILL.md generation | `SkillWriter` |
| `mcp_servers/gmail/server.py` | FastMCP instance + tool registration | `mcp` |
| `mcp_servers/gmail/client.py` | Gmail REST/MIME/label helpers | `api_*()`, `build_raw()`, `resolve_label_ids()` |
| `mcp_servers/gmail/auth.py` | OAuth token read/refresh | `get_access_token()` |
| `mcp_servers/gmail/tools_read.py` | Read-tier tools (threads, message, labels, drafts) | `register(mcp)` |
| `mcp_servers/gmail/tools_write.py` | Write-tier tools (send/reply, state, labels, trash) | `register(mcp)` |
| `mcp_servers/gmail/tools_drafts.py` | Draft create/send/delete | `register(mcp)` |
| `mcp_servers/gmail/tools_labels.py` | Label create/delete | `register(mcp)` |
| `frontend/src/components/Markdown.tsx` | GFM markdown rendering (lists/tables/headings/links + syntax-highlighted code) themed for Command Deck | `Markdown` |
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
| `AGENT_WORKSPACE_ROOTS` | cwd | `os.pathsep`-separated allowlist of roots the file tools may touch (sandbox). Unset = current working dir only. |
| `TOKEN_ENCRYPTION_KEY` | — | Fernet key (urlsafe-base64 32 bytes). When set, OAuth tokens + custom-connector client secrets are encrypted at rest. Unset = plaintext (dev). |
| `GMAIL_CLIENT_ID` | — | Google OAuth client ID for Gmail connector |
| `GMAIL_CLIENT_SECRET` | — | Google OAuth client secret for Gmail connector |
| `JIRA_BASE_URL` | — | Jira Cloud base URL, e.g. `https://your-domain.atlassian.net` |
| `JIRA_EMAIL` | — | Atlassian account email (Basic Auth username for Jira tools) |
| `JIRA_API_TOKEN` | — | Jira API token ([create here](https://id.atlassian.com/manage-profile/security/api-tokens)) |

> **Gmail OAuth scope:** the Gmail connector now requests `https://mail.google.com/`
> (full access) — required for label management, drafts, and permanent delete.
> Existing connections must be **reconnected** in Settings → Connectors once to
> grant the new scope (the old `gmail.modify`/`readonly` tokens lack it).
| `GOOGLE_CALENDAR_CLIENT_ID` | — | Google OAuth client ID for Calendar connector |
| `GOOGLE_CALENDAR_CLIENT_SECRET` | — | Google OAuth client secret for Calendar connector |

---

## Database Schema

### Tables

| Table | Purpose | Key Columns |
|---|---|---|
| `conversations` | Chat history metadata | `id` (PK), `title`, `created_at`, `updated_at` |
| `connector_tokens` | OAuth tokens for catalog + custom connectors | `name` (PK), `provider`, `access_token`, `refresh_token`, `expires_at`, `scopes`, `needs_reauth` |
| `custom_connectors` | Custom OAuth connector definitions | `name` (PK), `label`, `description`, `mcp_url`, `transport`, `auth_url`, `token_url`, `client_id`, `client_secret` (encrypted if key set), `scopes`, `created_at` |
| `oauth_states` | Single-use anti-CSRF OAuth `state` + PKCE verifier (TTL 10 min) | `state` (PK), `connector_name`, `code_verifier`, `created_at` |

**Note:** LangGraph message history (checkpoints, writes) is persisted separately by AsyncSqliteSaver in the same `chatbot.db` file.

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
| `POST` | `/api/conversations/{id}/regenerate` | Drop last assistant turn, re-generate → SSE stream |
| `POST` | `/api/conversations/{id}/edit` | Replace last user message + re-generate → SSE stream |
| `GET` | `/api/mcp/servers` | List MCP servers |
| `POST` | `/api/mcp/servers` | Add MCP server |
| `DELETE` | `/api/mcp/servers/{name}` | Remove MCP server |
| `GET` | `/api/tools` | List all available tools |
| `GET` | `/api/models` | Get the persisted provider/model catalogue (or defaults) |
| `PUT` | `/api/models` | Replace + persist the full provider/model catalogue |
| `GET` | `/api/connectors` | List connector catalog + live status (includes custom connectors with `is_custom:true`) |
| `POST` | `/api/connectors/custom` | Create a custom OAuth connector (hybrid: auto-discovery → manual fields → needs_manual flag) |
| `GET` | `/api/connectors/custom/{name}/auth` | Get PKCE authorization URL for a custom connector |
| `GET` | `/api/connectors/{name}/auth` | Get OAuth URL (works for both catalog + custom connectors) |
| `GET` | `/api/connectors/{name}/callback` | OAuth callback (endpoint-driven, handles both catalog + custom) |
| `POST` | `/api/connectors/{name}/connect` | Connect a catalog remote connector (SSE) with optional bearer token |
| `DELETE` | `/api/connectors/{name}` | Disconnect connector + remove tokens (works for both catalog + custom) |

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
| `server/core/database.py` | 126 |
| `server/core/llm_factory.py` | 46 |
| `server/core/graph_manager.py` | 42 |
| `server/api/models.py` | ~40 |
| `server/api/chat.py` | ~120 |
| `server/api/conversations.py` | ~150 |
| `server/api/connectors.py` | 255 |
| `server/api/custom_connectors.py` | 143 |
| `server/api/mcp.py` | ~30 |
| `server/api/tools.py` | ~30 |
| `server/connectors/catalog.py` | 90 |
| `server/connectors/oauth.py` | 86 |
| `server/connectors/discovery.py` | 86 |
| `server/connectors/custom_store.py` | 57 |
| `server/connectors/store.py` | 131 |
| `agent/graph.py` | 262 |
| `agent/state.py` | 21 |
| `agent/tokens.py` | 203 |
| `agent/logger.py` | 88 |
| `agent/tools/file_tools.py` | 233 |
| `agent/tools/web_search.py` | 68 |
| `agent/tools/jira_client.py` | 64 |
| `agent/tools/jira_tools.py` | 182 |
| `agent/tools/jira_project_tools.py` | 106 |
| `agent/tools/jira_issue_edit_tools.py` | 183 |
| `agent/mcp/connector.py` | 209 |
| `agent/mcp/skill_writer.py` | 149 |
| `frontend/src/components/ConnectorsTab.tsx` | 36 |
| `frontend/src/components/ConnectorCard.tsx` | 266 |
| `frontend/src/components/AddCustomConnector.tsx` | 92 |
| `frontend/src/components/InputBar.tsx` | 180 |
| `frontend/src/components/Message.tsx` | 159 |
| `frontend/src/components/Sidebar.tsx` | 238 |
| `frontend/src/components/SlashCommandMenu.tsx` | 39 |
| `frontend/src/index.css` | 135 |
| `frontend/src/hooks/useSlashCommands.ts` | ~100 |
| `mcp_servers/gmail/server.py` | 19 |
| `mcp_servers/gmail/client.py` | 128 |
| `mcp_servers/gmail/auth.py` | 85 |
| `mcp_servers/gmail/tools_read.py` | 120 |
| `mcp_servers/gmail/tools_write.py` | 126 |
| `mcp_servers/gmail/tools_drafts.py` | 44 |
| `mcp_servers/gmail/tools_labels.py` | 28 |

All files are under the **300-line limit**.

---

## Custom OAuth MCP Connector Feature

The chatbot now supports **user-defined custom OAuth connectors** for any MCP server, with automatic metadata discovery and PKCE-protected authentication.

### Components

1. **Backend discovery** (`server/connectors/discovery.py`): Probes `.well-known/oauth-protected-resource` and `.well-known/oauth-authorization-server` for OAuth metadata; falls back to manual form if unavailable.

2. **OAuth helpers** (`server/connectors/oauth.py`): Generic PKCE + OAuth2 flow (no provider hardcoding). Handles authorization URL generation, code exchange, and token refresh.

3. **Endpoints** (`server/api/connectors.py` + `server/api/custom_connectors.py`):
   - `POST /api/connectors/custom` — Create custom connector (hybrid: auto-discovery → manual form).
   - `GET /api/connectors/custom/{name}/auth` — PKCE authorization URL.
   - `GET /api/connectors` — Now includes `is_custom:true` entries for custom connectors.
   - `DELETE /api/connectors/{name}` — Works for both catalog and custom connectors.

4. **Frontend** (`frontend/src/components/AddCustomConnector.tsx` + `frontend/src/components/ConnectorCard.tsx`): Hybrid form (auto-discovery with manual OAuth field fallback); per-connector card UI.

5. **Token refresh** (`server/connectors/store.py`): Endpoint-driven `refresh_if_needed(name, token_url, ...)` — no longer Google-only, works with any OAuth provider and custom connectors.

6. **PKCE** — Always enabled for custom connectors (S256 challenge method).

### Database

The `custom_connectors` table stores:
- OAuth metadata (auth_url, token_url, client_id, client_secret)
- MCP metadata (mcp_url, transport, scopes)
- User-facing info (name, label, description, created_at)

Tokens for custom connectors live in the existing `connector_tokens` table (keyed by name).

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
