# Slash Commands Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add a slash command popup to the React chat input that dispatches `/help`, `/tools`, `/tokens`, `/compact`, `/clear`, `/permissions`, and `/revoke` by calling existing REST endpoints and rendering responses as system messages in chat.

**Architecture:** Frontend-only — no backend changes. When the user types `/`, a filtered popup appears above the input bar. Selecting a command clears the input and calls the appropriate `api.*` method, appending a `role: 'system'` message to the chat via Zustand. The `Message` component gains a `system` rendering branch.

**Tech Stack:** React 18, TypeScript, Zustand, Tailwind CSS, existing `api/client.ts` endpoints

**Note:** The frontend has no test runner configured (`package.json` has no vitest/jest). Tasks skip automated tests — verify manually by running `cd frontend && npm run dev`.

---

## File Map

| Status | File | Responsibility |
|---|---|---|
| NEW | `frontend/src/hooks/useSlashCommands.ts` | Command definitions + dispatch logic |
| NEW | `frontend/src/components/SlashCommandMenu.tsx` | Filtered popup UI |
| MOD | `frontend/src/components/InputBar.tsx` | Slash detection, menu integration |
| MOD | `frontend/src/components/Message.tsx` | System message rendering |
| MOD | `ARCHITECTURE.md` | Update component list + file sizes |

---

### Task 1: Create `useSlashCommands` hook

**Files:**
- Create: `frontend/src/hooks/useSlashCommands.ts`

- [ ] **Step 1: Create the hook file**

```typescript
// frontend/src/hooks/useSlashCommands.ts
import { useCallback } from 'react'
import { api } from '../api/client'
import { useStore } from '../store/store'
import { useChat } from './useChat'
import { nanoid } from '../utils/nanoid'

export interface SlashCommand {
  name: string
  description: string
}

export const COMMANDS: SlashCommand[] = [
  { name: 'compact',     description: 'Compress conversation context' },
  { name: 'clear',       description: 'Delete conversation and start fresh' },
  { name: 'help',        description: 'Show all available commands' },
  { name: 'permissions', description: 'Show session tool permissions' },
  { name: 'revoke',      description: 'Revoke a tool permission' },
  { name: 'tokens',      description: 'Show token usage stats' },
  { name: 'tools',       description: 'List all available tools' },
]

export function useSlashCommands(convId: string) {
  const appendMessage = useStore((s) => s.appendMessage)
  const removeConversation = useStore((s) => s.removeConversation)
  const setActiveConvId = useStore((s) => s.setActiveConvId)
  const { sendMessage } = useChat()

  const sysMsg = useCallback((cmd: string, content: string) => {
    appendMessage(convId, {
      id: nanoid(),
      role: 'system',
      parts: [{ type: 'text', content: `/${cmd}\n\n${content}` }],
    })
  }, [convId, appendMessage])

  const dispatch = useCallback(async (name: string) => {
    try {
      switch (name) {
        case 'help':
          sysMsg('help',
            '**Commands**\n\n' +
            COMMANDS.map(c => `\`/${c.name}\` — ${c.description}`).join('\n')
          )
          break

        case 'tools': {
          const tools = await api.tools.list()
          const lines = tools.map(t => `\`${t.name}\` — ${t.description}`).join('\n')
          sysMsg('tools', `**${tools.length} tools available**\n\n${lines}`)
          break
        }

        case 'tokens': {
          const stats = await api.conversations.tokens(convId)
          const byRole = Object.entries(stats.by_role)
            .map(([role, count]) => `${role}: ${(count as number).toLocaleString()}`)
            .join(' · ')
          sysMsg('tokens',
            `**Token usage** — ${stats.total.toLocaleString()} / ${stats.limit.toLocaleString()} (${stats.usage_pct}%)\n\n${byRole}`
          )
          break
        }

        case 'compact':
          await api.conversations.compact(convId)
          sysMsg('compact', 'Context compacted. Tokens freed up.')
          break

        case 'clear':
          await api.conversations.delete(convId)
          removeConversation(convId)
          setActiveConvId(null)
          break

        case 'permissions': {
          const { permissions } = await api.conversations.permissions(convId)
          if (permissions.length === 0) {
            sysMsg('permissions', '**Session permissions** — no tools auto-approved')
          } else {
            sysMsg('permissions',
              `**Session permissions** — ${permissions.length} tool${permissions.length > 1 ? 's' : ''} auto-approved\n\n` +
              permissions.map(p => `\`${p}\``).join(', ')
            )
          }
          break
        }

        case 'revoke':
          await sendMessage(convId, '/revoke')
          break
      }
    } catch (err) {
      appendMessage(convId, {
        id: nanoid(),
        role: 'system',
        parts: [{ type: 'text', content: `/error\n\n**Error running \`/${name}\`:** ${err instanceof Error ? err.message : String(err)}` }],
      })
    }
  }, [convId, sysMsg, appendMessage, removeConversation, setActiveConvId, sendMessage])

  return { commands: COMMANDS, dispatch }
}
```

- [ ] **Step 2: Verify TypeScript compiles**

```bash
cd /home/ravi-ahuja/Projects/agent-chatbot/frontend && npx tsc --noEmit 2>&1 | head -20
```

Expected: no errors (or only pre-existing errors unrelated to this file).

- [ ] **Step 3: Commit**

```bash
cd /home/ravi-ahuja/Projects/agent-chatbot
git add frontend/src/hooks/useSlashCommands.ts
git commit -m "feat: add useSlashCommands hook with command dispatch"
```

---

### Task 2: Create `SlashCommandMenu` component

**Files:**
- Create: `frontend/src/components/SlashCommandMenu.tsx`

- [ ] **Step 1: Create the component**

```typescript
// frontend/src/components/SlashCommandMenu.tsx
import type { SlashCommand } from '../hooks/useSlashCommands'

interface Props {
  query: string
  selectedIndex: number
  commands: SlashCommand[]
  onSelect: (name: string) => void
}

export function SlashCommandMenu({ query, selectedIndex, commands, onSelect }: Props) {
  const filtered = commands.filter(c => c.name.startsWith(query.toLowerCase()))
  if (filtered.length === 0) return null

  const clampedIndex = Math.min(selectedIndex, filtered.length - 1)

  return (
    <div className="absolute bottom-full left-0 right-0 mb-1 bg-[#1e1e30] border border-white/20 rounded-xl overflow-hidden shadow-2xl z-50">
      <div className="px-3 py-1 text-white/30 text-[10px] tracking-widest border-b border-white/10 uppercase">
        Commands
      </div>
      {filtered.map((cmd, i) => (
        <button
          key={cmd.name}
          onMouseDown={(e) => { e.preventDefault(); onSelect(cmd.name) }}
          className={`w-full flex items-center justify-between px-3 py-2 text-left text-sm transition-colors border-t border-white/5 first:border-t-0 ${
            i === clampedIndex
              ? 'bg-accent/15 border-l-2 border-l-accent text-accent'
              : 'text-white/80 hover:bg-white/5'
          }`}
        >
          <span className="font-medium font-mono">/{cmd.name}</span>
          <span className="text-white/40 text-xs">{cmd.description}</span>
        </button>
      ))}
      <div className="px-3 py-1 text-white/20 text-[10px] border-t border-white/10">
        ↑↓ navigate · Enter select · Esc cancel
      </div>
    </div>
  )
}
```

> **Note on `onMouseDown` vs `onClick`:** Using `onMouseDown` with `e.preventDefault()` prevents the textarea from losing focus before the click registers. Without this, the textarea's `onBlur` fires first and hides the menu before `onClick` can trigger.

- [ ] **Step 2: Verify TypeScript compiles**

```bash
cd /home/ravi-ahuja/Projects/agent-chatbot/frontend && npx tsc --noEmit 2>&1 | head -20
```

Expected: no errors.

- [ ] **Step 3: Commit**

```bash
cd /home/ravi-ahuja/Projects/agent-chatbot
git add frontend/src/components/SlashCommandMenu.tsx
git commit -m "feat: add SlashCommandMenu popup component"
```

---

### Task 3: Wire slash commands into `InputBar`

**Files:**
- Modify: `frontend/src/components/InputBar.tsx`

- [ ] **Step 1: Replace `InputBar.tsx` with the updated version**

```typescript
// frontend/src/components/InputBar.tsx
/**
 * InputBar — Claude-style chat input with slash command support.
 *
 * Layout:
 *   ┌───────────────────────────────────────────┐
 *   │  <SlashCommandMenu (absolute, above)>     │
 *   │  <textarea grows up to ~5 lines>          │
 *   │                                           │
 *   │  [action buttons …]          [Send ▲]     │
 *   └───────────────────────────────────────────┘
 */

import { useRef, useState, useCallback } from 'react'
import { ArrowUp, Loader } from 'lucide-react'
import { useStore } from '../store/store'
import { useChat } from '../hooks/useChat'
import { useSlashCommands } from '../hooks/useSlashCommands'
import { ModelSelector } from './ModelSelector'
import { SlashCommandMenu } from './SlashCommandMenu'

interface Props {
  convId: string
}

export function InputBar({ convId }: Props) {
  const [text, setText] = useState('')
  const [menuIndex, setMenuIndex] = useState(0)
  const textareaRef = useRef<HTMLTextAreaElement>(null)
  const isStreaming = useStore((s) => s.streaming[convId] ?? false)
  const pendingApproval = useStore((s) => s.pendingApproval)
  const { sendMessage } = useChat()
  const { commands, dispatch } = useSlashCommands(convId)

  const disabled = isStreaming || !!pendingApproval
  const canSend = text.trim().length > 0 && !disabled

  const showMenu = text.startsWith('/') && !disabled
  const menuQuery = showMenu ? text.slice(1) : ''
  const filteredCommands = commands.filter(c => c.name.startsWith(menuQuery.toLowerCase()))

  const selectCommand = useCallback((name: string) => {
    setText('')
    if (textareaRef.current) textareaRef.current.style.height = 'auto'
    dispatch(name)
  }, [dispatch])

  const submit = async () => {
    const msg = text.trim()
    if (!msg || disabled) return
    setText('')
    if (textareaRef.current) {
      textareaRef.current.style.height = 'auto'
    }
    await sendMessage(convId, msg)
  }

  const autoResize = () => {
    const el = textareaRef.current
    if (!el) return
    el.style.height = 'auto'
    el.style.height = Math.min(el.scrollHeight, 220) + 'px'
  }

  const onKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (showMenu && filteredCommands.length > 0) {
      if (e.key === 'ArrowDown') {
        e.preventDefault()
        setMenuIndex(i => (i + 1) % filteredCommands.length)
        return
      }
      if (e.key === 'ArrowUp') {
        e.preventDefault()
        setMenuIndex(i => (i - 1 + filteredCommands.length) % filteredCommands.length)
        return
      }
      if (e.key === 'Enter') {
        e.preventDefault()
        const cmd = filteredCommands[Math.min(menuIndex, filteredCommands.length - 1)]
        if (cmd) selectCommand(cmd.name)
        return
      }
      if (e.key === 'Escape') {
        setText('')
        return
      }
    }
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault()
      submit()
    }
  }

  const handleChange = (e: React.ChangeEvent<HTMLTextAreaElement>) => {
    setText(e.target.value)
    setMenuIndex(0)
    autoResize()
  }

  const placeholder = pendingApproval
    ? 'Approve or deny the tool request above…'
    : isStreaming
    ? 'Agent is thinking…'
    : 'Message the agent…'

  return (
    <div className="px-4 pb-5 pt-2">
      <div className="relative">
        {showMenu && filteredCommands.length > 0 && (
          <SlashCommandMenu
            query={menuQuery}
            selectedIndex={menuIndex}
            commands={commands}
            onSelect={selectCommand}
          />
        )}
        <div
          className={`flex flex-col bg-input-bg rounded-2xl border transition-all duration-150 ${
            disabled
              ? 'border-white/[0.07] opacity-75'
              : 'border-white/[0.12] hover:border-white/[0.18] focus-within:border-white/25'
          }`}
        >
          {/* Textarea */}
          <textarea
            ref={textareaRef}
            value={text}
            onChange={handleChange}
            onKeyDown={onKeyDown}
            disabled={disabled}
            placeholder={placeholder}
            rows={1}
            className="w-full bg-transparent text-white text-[15px] placeholder-white/30 resize-none outline-none leading-relaxed px-4 pt-3.5 pb-2 min-h-[52px] max-h-[220px] overflow-y-auto"
          />

          {/* Bottom action row */}
          <div className="flex items-center justify-between px-3 pb-3 pt-1">
            {/* Left: model selector */}
            <div className="flex items-center gap-2">
              <ModelSelector />
            </div>

            {/* Right: Send button */}
            <button
              onClick={submit}
              disabled={!canSend && !isStreaming}
              title={isStreaming ? 'Generating…' : 'Send (Enter)'}
              className={`w-8 h-8 rounded-full flex items-center justify-center shrink-0 transition-all duration-150 ${
                isStreaming
                  ? 'bg-white/15 cursor-default'
                  : canSend
                  ? 'bg-white text-black hover:bg-white/90 shadow-sm'
                  : 'bg-white/10 text-white/25 cursor-not-allowed'
              }`}
            >
              {isStreaming ? (
                <Loader size={14} className="animate-spin text-white/60" />
              ) : (
                <ArrowUp size={15} strokeWidth={2.5} />
              )}
            </button>
          </div>
        </div>
      </div>

      <p className="text-center text-white/20 text-xs mt-2 select-none">
        Agent can make mistakes — always verify important outputs.
      </p>
    </div>
  )
}
```

- [ ] **Step 2: Verify TypeScript compiles**

```bash
cd /home/ravi-ahuja/Projects/agent-chatbot/frontend && npx tsc --noEmit 2>&1 | head -20
```

Expected: no errors.

- [ ] **Step 3: Manual smoke test**

Run the dev server:
```bash
cd /home/ravi-ahuja/Projects/agent-chatbot/frontend && npm run dev
```

Open the UI, open a conversation, type `/` in the input bar.
Expected: popup appears above the input showing all 7 commands.
Type `/to` — expected: filtered to `/tokens` and `/tools`.
Press ↓ to move highlight, press Enter — expected: command executes, input clears.

- [ ] **Step 4: Commit**

```bash
cd /home/ravi-ahuja/Projects/agent-chatbot
git add frontend/src/components/InputBar.tsx
git commit -m "feat: wire slash command menu into InputBar"
```

---

### Task 4: Add system message rendering to `Message`

**Files:**
- Modify: `frontend/src/components/Message.tsx`

- [ ] **Step 1: Add the `system` branch**

Add this block immediately after the `isUser` check (before the assistant return), around line 19 in `Message.tsx`:

```typescript
  /* ── System message ────────────────────────────────────────────────────── */
  if (message.role === 'system') {
    const raw = message.parts[0]?.type === 'text' ? message.parts[0].content : ''
    // First line is "/<cmdname>" — used as header label
    const newlineIdx = raw.indexOf('\n\n')
    const header = newlineIdx > 0 ? raw.slice(0, newlineIdx) : null
    const body = newlineIdx > 0 ? raw.slice(newlineIdx + 2) : raw

    return (
      <div className="flex justify-center mb-4 px-4">
        <div className="max-w-[80%] bg-white/5 border border-white/10 rounded-xl px-4 py-3">
          {header && (
            <div className="text-white/30 text-[10px] tracking-widest mb-2 uppercase font-mono">
              ⚡ {header}
            </div>
          )}
          <div className="text-white/80 text-[14px] leading-relaxed">
            <TextWithMarkdown content={body} />
          </div>
        </div>
      </div>
    )
  }
```

The full updated `Message.tsx` with this change inserted (for reference — insert only the block above, not the whole file):

The insertion point is after line 18 (`const isUser = message.role === 'user'`) and before line 20 (`if (isUser) {`). The final structure will be:

```
isUser check
system check  ← insert here
user return
assistant return
```

- [ ] **Step 2: Verify TypeScript compiles**

```bash
cd /home/ravi-ahuja/Projects/agent-chatbot/frontend && npx tsc --noEmit 2>&1 | head -20
```

Expected: no errors.

- [ ] **Step 3: Manual smoke test**

With the dev server running, type `/` → select `/help`.
Expected: a centered card appears in the chat with `⚡ /help` header and the list of commands formatted in markdown.

Type `/tokens`.
Expected: token usage stats card appears.

- [ ] **Step 4: Commit**

```bash
cd /home/ravi-ahuja/Projects/agent-chatbot
git add frontend/src/components/Message.tsx
git commit -m "feat: render system messages as centered command response cards"
```

---

### Task 5: Update `ARCHITECTURE.md`

**Files:**
- Modify: `ARCHITECTURE.md`

- [ ] **Step 1: Add new files to Directory Structure**

In the `frontend/src/` section, add to components and hooks:

```
│           ├── SlashCommandMenu.tsx  # Slash command popup (filters + keyboard nav)
```
(after `InputBar.tsx` line)

```
│   ├── hooks/
│   │   ├── useChat.ts    # SSE streaming hook (send/resume)
│   │   └── useSlashCommands.ts  # Slash command definitions + dispatch
```

- [ ] **Step 2: Add to Module Responsibilities table**

Add these rows:

```
| `frontend/src/components/SlashCommandMenu.tsx` | Filtered slash command popup | `SlashCommandMenu` |
| `frontend/src/hooks/useSlashCommands.ts` | Command list + REST dispatch | `useSlashCommands`, `COMMANDS` |
```

- [ ] **Step 3: Add to File Size Reference**

```
| `frontend/src/components/SlashCommandMenu.tsx` | ~40 |
| `frontend/src/hooks/useSlashCommands.ts` | ~75 |
```

Update `InputBar.tsx` line count to `~120` and `Message.tsx` to `~145`.

- [ ] **Step 4: Commit**

```bash
cd /home/ravi-ahuja/Projects/agent-chatbot
git add ARCHITECTURE.md
git commit -m "docs: update ARCHITECTURE.md for slash commands feature"
```
