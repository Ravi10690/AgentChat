# Project Restructure — Design Spec
**Date:** 2026-04-10  
**Status:** Approved

---

## Overview

Reorganize the project into clean layers. Three changes:
1. Delete root-level junk (AI tool configs, stray files, duplicate TODO)
2. Reorganize `server/` into `api/`, `core/`, `connectors/` subdirectories
3. Reorganize `agent/` into `core/`, `utils/` subdirectories

No behavior changes — pure file moves and import updates.

---

## Root Cleanup

**Delete:**
- `.cursorrules`
- `.windsurfrules`
- `.opencode.json`
- `AGENTS.md`
- `GEMINI.md`
- `TODO.Md` (duplicate of `TODO.md`)
- `check.ipynb`

**Keep unchanged:** everything else.

---

## Server Reorganization

### Before
```
server/
├── main.py
├── chat.py
├── conversations.py
├── mcp_api.py
├── tools_api.py
├── connectors_api.py
├── connector_catalog.py
├── connector_store.py
├── database.py
├── graph_manager.py
├── llm_factory.py
└── models.py
```

### After
```
server/
├── main.py
├── api/
│   ├── __init__.py
│   ├── chat.py
│   ├── conversations.py
│   ├── mcp.py
│   ├── tools.py
│   └── connectors.py
├── core/
│   ├── __init__.py
│   ├── database.py
│   ├── graph_manager.py
│   ├── llm_factory.py
│   └── models.py
└── connectors/
    ├── __init__.py
    ├── catalog.py
    └── store.py
```

### Import changes in server/
| Old import | New import |
|---|---|
| `from .chat import router` | `from .api.chat import router` |
| `from .conversations import router` | `from .api.conversations import router` |
| `from .mcp_api import router` | `from .api.mcp import router` |
| `from .tools_api import router` | `from .api.tools import router` |
| `from .connectors_api import router` | `from .api.connectors import router` |
| `from .database import ...` | `from .core.database import ...` |
| `from .graph_manager import ...` | `from .core.graph_manager import ...` |
| `from .llm_factory import ...` | `from .core.llm_factory import ...` |
| `from .models import ...` | `from .core.models import ...` |
| `from .connector_catalog import ...` | `from .connectors.catalog import ...` |
| `from .connector_store import ...` | `from .connectors.store import ...` |

---

## Agent Reorganization

### Before
```
agent/
├── graph.py
├── state.py
├── tokens.py
├── logger.py
├── tools/
└── mcp/
```

### After
```
agent/
├── logger.py          ← stays at root (imported by all submodules)
├── core/
│   ├── __init__.py
│   ├── graph.py
│   └── state.py
├── utils/
│   ├── __init__.py
│   └── tokens.py
├── tools/             ← unchanged
└── mcp/               ← unchanged
```

### Import changes across codebase
| Old import | New import |
|---|---|
| `from agent.graph import ...` | `from agent.core.graph import ...` |
| `from agent.state import ...` | `from agent.core.state import ...` |
| `from agent.tokens import ...` | `from agent.utils.tokens import ...` |
| `from agent.logger import ...` | `from agent.logger import ...` (unchanged) |

---

## Tests

After restructure, run `uv run pytest tests/ -v` — all 14 tests must pass.

---

## Out of Scope
- No logic changes
- No frontend changes
- No new features
