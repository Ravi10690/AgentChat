# Agent Chatbot — Architecture & Code Structure

> **Keep this file up to date.** Whenever code is added, moved, or removed,
> update the relevant section here before finishing the task.

---

## Overview

A LangGraph-powered AI agent chatbot with a Chainlit web UI.  
The agent can read/write files, search the web, connect to MCP servers, and
ask the user to approve every tool call before executing it.

**Stack:** Python 3.13 · Chainlit · LangGraph · LangChain · uv

**Entry point:** `chainlit run app.py`

---

## Directory Structure

```
agent-chatbot/
│
├── app.py                    # Thin Chainlit entry point — imports app/ to register handlers
│
├── app/                      # UI layer — Chainlit handlers, split by responsibility
│   ├── __init__.py
│   ├── config.py             # Constants: token limits, slash command definitions
│   ├── data_layer.py         # InMemoryDataLayer — enables on_chat_resume
│   ├── llm_factory.py        # create_llm() — builds the LLM from env vars
│   ├── graph_manager.py      # get_graph() / get_llm() / invalidate_graph() singletons
│   ├── session.py            # @cl.on_chat_start, @cl.on_chat_resume
│   ├── message_handler.py    # @cl.on_message, handle_slash_command() router
│   ├── agent_runner.py       # run_agent() — streams graph output to UI
│   ├── tool_approval.py      # show_tool_approval(), @cl.action_callback handlers
│   ├── context_manager.py    # /tokens, /compact, _auto_compact_if_needed()
│   ├── mcp_ui.py             # /mcp, /mcp-add, /mcp-remove commands
│   └── tools_ui.py           # /tools command
│
├── agent/                    # Core agent logic — no Chainlit dependency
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
├── skills/                   # Auto-generated — one subfolder per MCP connector
│   └── <name>/
│       └── SKILL.md          # Tool docs injected into agent system prompt
│
├── public/
│   └── commands.js           # Browser script — auto-submits slash commands on one Enter
│
├── logs/
│   └── agent.log             # Rotating log (5 MB × 3 files, always DEBUG level)
│
├── mcp_config.json           # Persisted MCP server configs (auto-managed)
├── chainlit.md               # Chainlit welcome/about page (edit to customise)
├── .env                      # Secrets — API keys (never commit)
├── .env.example              # Template for .env
├── pyproject.toml            # Project metadata & dependencies
├── uv.lock                   # Locked dependency tree
└── run.sh                    # Quick-start script (installs uv, syncs deps, runs app)
```

---

## Layer Architecture

```
┌─────────────────────────────────────────────────────────┐
│                    CHAINLIT UI  (app/)                  │
│  session · message_handler · agent_runner               │
│  tool_approval · context_manager · mcp_ui · tools_ui   │
└─────────────┬───────────────────────┬───────────────────┘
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
User types message
      │
      ▼
on_message()                    app/message_handler.py
      │
      ├─ slash command? ──────► handle_slash_command()
      │
      └─ regular text ────────► run_agent()            app/agent_runner.py
                                      │
                                      ├─ _auto_compact_if_needed()
                                      │
                                      ├─ graph.astream_events()
                                      │        │
                                      │   on_chat_model_stream ──► stream tokens to UI
                                      │   on_tool_start        ──► cl.Step (tool UI)
                                      │   on_tool_end          ──► update cl.Step
                                      │   on_graph_interrupt   ──► _handle_interrupts()
                                      │
                                      └─ check graph state for silent interrupts
                                               │
                                               ▼
                                       show_tool_approval()     app/tool_approval.py
                                               │
                                        User clicks button
                                               │
                                       _resume_after_decision()
                                               │
                                       run_agent(resume_command=...)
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
| `app/config.py` | App-wide constants from env | `CONTEXT_TOKEN_LIMIT`, `SLASH_COMMANDS` |
| `app/data_layer.py` | Chainlit thread persistence | `InMemoryDataLayer` |
| `app/llm_factory.py` | LLM construction | `create_llm()` |
| `app/graph_manager.py` | LLM + graph singletons | `get_graph()`, `get_llm()`, `invalidate_graph()` |
| `app/session.py` | Chat session lifecycle | `on_chat_start`, `on_chat_resume` |
| `app/message_handler.py` | Route incoming messages | `on_message`, `handle_slash_command` |
| `app/agent_runner.py` | Stream graph → UI | `run_agent()` |
| `app/tool_approval.py` | Tool approval UI + callbacks | `show_tool_approval()`, action callbacks |
| `app/context_manager.py` | Token counting + compaction | `handle_tokens()`, `handle_compact()`, `_auto_compact_if_needed()` |
| `app/mcp_ui.py` | MCP connector commands | `show_mcp_panel()`, `handle_mcp_add()`, `handle_mcp_remove()` |
| `app/tools_ui.py` | Tools listing | `show_tools_list()` |
| `agent/graph.py` | LangGraph graph definition | `build_graph()`, `mcp_manager`, `SYSTEM_PROMPT` |
| `agent/state.py` | Graph state schema | `AgentState` |
| `agent/tokens.py` | Token counting + compaction | `count_tokens()`, `compact_messages()`, `token_stats()` |
| `agent/logger.py` | Logging setup | `get_logger()` |
| `agent/tools/file_tools.py` | File operation tools | `FILE_TOOLS` list |
| `agent/tools/web_search.py` | Web search tool | `WEB_TOOLS` list |
| `agent/mcp/connector.py` | MCP server lifecycle | `MCPConnectorManager` |
| `agent/mcp/skill_writer.py` | SKILL.md generation | `SkillWriter` |

---

## Circular Dependency Resolution

`agent_runner` → `tool_approval` → `agent_runner` (would be circular).

**Fix:** `tool_approval._resume_after_decision()` lazy-imports `run_agent`:
```python
async def _resume_after_decision(payload):
    from .agent_runner import run_agent  # lazy — breaks the cycle
    ...
```
Same pattern applies: `agent_runner._handle_interrupts()` lazy-imports `show_tool_approval`.

---

## Environment Variables

| Variable | Default | Purpose |
|---|---|---|
| `OPENAI_API_KEY` | — | OpenAI provider |
| `OPENAI_MODEL` | `gpt-4o` | OpenAI model name |
| `OLLAMA_API_KEY` | — | Ollama cloud provider |
| `ANTHROPIC_API_KEY` | — | Anthropic provider (future) |
| `TAVILY_API_KEY` | — | Tavily web search fallback |
| `CONTEXT_TOKEN_LIMIT` | `128000` | Max tokens before auto-compact |
| `AUTO_COMPACT_THRESHOLD` | `80` | % usage that triggers auto-compact |
| `LOG_LEVEL` | `INFO` | Console log level |

---

## Slash Commands

| Command | Handler | Module |
|---|---|---|
| `/help` | `_show_help()` | `message_handler.py` |
| `/tools` | `show_tools_list()` | `tools_ui.py` |
| `/tokens` | `handle_tokens()` | `context_manager.py` |
| `/compact` | `handle_compact()` | `context_manager.py` |
| `/mcp` | `show_mcp_panel()` | `mcp_ui.py` |
| `/mcp-add` | `handle_mcp_add()` | `mcp_ui.py` |
| `/mcp-remove` | `handle_mcp_remove()` | `mcp_ui.py` |
| `/permissions` | `_handle_permissions()` | `message_handler.py` |
| `/revoke` | `_handle_revoke()` | `message_handler.py` |
| `/clear` | `_handle_clear()` | `message_handler.py` |

---

## MCP Connector Lifecycle

```
/mcp-add github npx @modelcontextprotocol/server-github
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
         invalidate_graph()               app/graph_manager.py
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
| `app.py` | 27 |
| `app/config.py` | 34 |
| `app/data_layer.py` | 91 |
| `app/llm_factory.py` | 46 |
| `app/graph_manager.py` | 54 |
| `app/session.py` | 95 |
| `app/message_handler.py` | 145 |
| `app/agent_runner.py` | 206 |
| `app/tool_approval.py` | 128 |
| `app/context_manager.py` | 211 |
| `app/mcp_ui.py` | 127 |
| `app/tools_ui.py` | 31 |
| `agent/graph.py` | 240 |
| `agent/state.py` | 21 |
| `agent/tokens.py` | 203 |
| `agent/logger.py` | 88 |
| `agent/tools/file_tools.py` | 233 |
| `agent/tools/web_search.py` | 68 |
| `agent/mcp/connector.py` | 209 |
| `agent/mcp/skill_writer.py` | 149 |

All files are under the **300-line limit**.

---

## How to Update This File

Update `ARCHITECTURE.md` whenever you:
- Add, rename, or delete a file or module
- Move a function between modules
- Add a new slash command
- Add a new tool or MCP server
- Change the graph topology
- Add or remove an environment variable
- Change the 300-line limit rule

Sections to update depend on what changed:
- New file → Directory Structure + Module Responsibilities + File Size Reference
- New command → Slash Commands table
- New env var → Environment Variables table
- Graph change → LangGraph Agent Graph diagram + Data Flow
