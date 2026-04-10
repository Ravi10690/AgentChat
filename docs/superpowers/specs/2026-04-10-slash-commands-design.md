# Slash Commands — Design Spec
_Date: 2026-04-10_

## Overview

Add slash command support to the React frontend. When the user types `/` in the input bar, a compact popup appears above it showing available commands, filtered as they type. Selecting a command dispatches it directly from the frontend (calling existing REST endpoints), and the response is rendered as a system message in the chat.

No backend changes required — all necessary endpoints already exist.

---

## Commands

| Command | Action | Dispatch |
|---|---|---|
| `/help` | Show all commands with descriptions | Inline — render static help text as system message |
| `/tools` | List available tools | `GET /api/tools` → system message |
| `/tokens` | Show token usage for current conversation | `GET /api/conversations/{id}/tokens` → system message |
| `/compact` | Compress conversation context | `POST /api/conversations/{id}/compact` → system message |
| `/clear` | Delete conversation and start fresh | `DELETE /api/conversations/{id}` → navigate away |
| `/permissions` | Show session tool permissions | `GET /api/conversations/{id}/permissions` → system message |
| `/revoke` | Revoke a tool permission | Send `/revoke` as a regular chat message — agent responds asking which tool |

---

## Component Architecture

### New: `SlashCommandMenu.tsx`

Popup rendered absolutely above the `InputBar` container. Receives:
- `query: string` — the text after `/` (empty = show all)
- `selectedIndex: number` — which item is highlighted
- `onSelect: (name: string) => void` — called when user clicks or presses Enter

Behaviour:
- Filters the command list by `name.startsWith(query.toLowerCase())`
- If no commands match, renders nothing (hidden)
- Shows command name (left) + description (right)
- Highlighted item has a blue left-border accent
- Footer: `↑↓ navigate · Enter select · Esc cancel`

### New: `useSlashCommands.ts`

Hook that owns command definitions and dispatch logic. Exports:

```ts
const { commands, dispatch } = useSlashCommands(convId)
```

- `commands` — static array of `{ name, description }` (used by menu for filtering)
- `dispatch(name)` — calls the correct API and appends a system message via `useStore.appendMessage`

Each dispatch handler:
- Calls the relevant `api.*` method
- On success: calls `appendMessage(convId, { id: nanoid(), role: 'system', parts: [{ type: 'text', content: '...' }] })`
- On error: appends a system error message
- `/revoke` is the exception: calls `useChat.sendMessage(convId, '/revoke')` instead

### Modified: `InputBar.tsx`

- Track `showMenu: boolean` and `menuIndex: number` in local state
- On `onChange`: if `text.startsWith('/')`, set `showMenu = true`; else `showMenu = false`; reset `menuIndex = 0`
- On `onKeyDown`:
  - `ArrowDown` — increment `menuIndex` (wrap)
  - `ArrowUp` — decrement `menuIndex` (wrap)
  - `Enter` when `showMenu` and a command is highlighted — select it, clear input, close menu
  - `Escape` — close menu
- Render `<SlashCommandMenu>` positioned above the input container when `showMenu` is true and filtered list is non-empty

### Modified: `Message.tsx`

Add a `system` role branch. System messages render as a centered, subdued card:
- Background: `bg-white/5`, border: `border-white/10`, rounded corners
- Header: small `⚡ /commandname` label in muted text
- Body: the command response content

---

## System Message Format

Handlers produce markdown-compatible text content that renders through the existing `TextWithMarkdown` component. Examples:

**`/tokens`**
```
**Token usage** — 14,820 / 128,000 (12%)
user: 4,210 · assistant: 10,610
```

**`/tools`**
```
**6 tools available**

`read_file` — Read file contents from disk
`write_file` — Write content to a file
...
```

**`/help`**
```
**Commands**

`/help` — Show all available commands
`/tools` — List all available tools
`/tokens` — Show token usage stats
`/compact` — Compress conversation context
`/clear` — Delete conversation and start fresh
`/permissions` — Show session tool permissions
`/revoke` — Revoke a tool permission (agent will ask which one)
```

**`/permissions`**
```
**Session permissions** — 2 tools auto-approved

`read_file`, `web_search`
```

**`/compact`**
```
Context compacted. Tokens freed up.
```

---

## Data Flow

```
User types "/" in InputBar
      │
      ▼
showMenu = true → render SlashCommandMenu above input
      │
User navigates (↑↓) and presses Enter (or clicks)
      │
      ▼
InputBar calls dispatch(commandName)     useSlashCommands.ts
      │
      ├─ most commands → api.* call → appendMessage (system)
      └─ /revoke       → useChat.sendMessage("/revoke") → SSE stream
```

---

## Files Touched

| Status | File | Change |
|---|---|---|
| NEW | `frontend/src/components/SlashCommandMenu.tsx` | Popup component |
| NEW | `frontend/src/hooks/useSlashCommands.ts` | Command defs + dispatch |
| MOD | `frontend/src/components/InputBar.tsx` | Slash detection + menu integration |
| MOD | `frontend/src/components/Message.tsx` | System message rendering |
| MOD | `ARCHITECTURE.md` | New files, updated component list |

All files stay under the 300-line limit.

---

## Out of Scope

- MCP commands (`/mcp`, `/mcp-add`, `/mcp-remove`) — handled by the Settings modal
- Argument input in the popup — `/revoke` delegates to the agent
- Persisting system messages to the backend — they are ephemeral (lost on refresh)
