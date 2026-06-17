# Context Window Slash Command Plan

**Goal:** Enhance `/tokens` with a visual progress bar and add a `/context` alias so users can quickly see the context window situation at a glance.

**What exists today:**
- `/tokens` command in `useSlashCommands.ts` — fetches `/api/conversations/{id}/tokens` and prints raw numbers as a system message
- Backend endpoint already returns: `total`, `limit`, `usage_pct`, `by_role`, `input_tokens`, `output_tokens`
- No visual element — just text

**What we're adding:**
- A unicode progress bar inside the existing `/tokens` output
- A colour-coded status label (🟢 OK / 🟡 Warning / 🔴 Critical) based on `usage_pct`
- A new `/context` command that is an alias for `/tokens` (just a more discoverable name)

**No backend changes needed** — all data already comes from the existing tokens endpoint.

---

## Files

| Action | Path | Purpose |
|--------|------|---------|
| Modify | `frontend/src/hooks/useSlashCommands.ts` | Enhance `/tokens` output + add `/context` command |

---

## Task 1: Enhance `/tokens` and add `/context`

### Step 1: Update `useSlashCommands.ts`

**Two changes in one file:**

**A) Add `/context` to the `COMMANDS` array** (after `tokens`):
```typescript
{ name: 'context', description: 'Show context window usage with visual bar' },
```

**B) Add a `buildTokenDisplay()` helper** above the `useSlashCommands` function:
```typescript
function buildTokenDisplay(stats: {
  total: number
  limit: number
  usage_pct: number
  by_role: Record<string, number>
  input_tokens: number
  output_tokens: number
}): string {
  // Progress bar: 20 chars wide
  const BAR_WIDTH = 20
  const filled = Math.round((stats.usage_pct / 100) * BAR_WIDTH)
  const bar = '█'.repeat(filled) + '░'.repeat(BAR_WIDTH - filled)

  // Colour-coded status
  const status =
    stats.usage_pct >= 90 ? '🔴 Critical' :
    stats.usage_pct >= 70 ? '🟡 Warning'  :
                             '🟢 OK'

  const byRole = Object.entries(stats.by_role)
    .map(([role, count]) => `${role}: ${(count as number).toLocaleString()}`)
    .join(' · ')

  const llmLine = (stats.input_tokens + stats.output_tokens) > 0
    ? `\n\n**LLM reported** — input: ${stats.input_tokens.toLocaleString()} · output: ${stats.output_tokens.toLocaleString()} · total: ${(stats.input_tokens + stats.output_tokens).toLocaleString()}`
    : ''

  return (
    `**Context window** — ${status}\n\n` +
    `\`[${bar}]\` ${stats.usage_pct}%\n\n` +
    `**Used:** ${stats.total.toLocaleString()} / ${stats.limit.toLocaleString()} tokens\n\n` +
    `**By role:** ${byRole}` +
    llmLine
  )
}
```

**C) Replace the `tokens` case and add `context` case:**
```typescript
case 'tokens':
case 'context': {
  const stats = await api.conversations.tokens(convId)
  sysMsg(name, buildTokenDisplay(stats))
  break
}
```

### Step 2: Verify in the browser

Start the dev server (`cd frontend && npm run dev`) and:
1. Open any conversation
2. Type `/tokens` → should show progress bar + status label
3. Type `/context` → should show the same output
4. Type `/help` → both commands should appear in the list

### Step 3: Commit

```bash
git add frontend/src/hooks/useSlashCommands.ts
git commit -m "feat: add visual context bar to /tokens and /context slash command"
```
