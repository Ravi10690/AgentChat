/**
 * Message — a single entry in the deck log.
 *
 * Operator (user): right-aligned panel, amber accent, "OPERATOR" tag
 * Agent (assistant): left log entry under a "◇ AGENT" header rail
 * System: a console notice band
 */

import { useState, lazy, Suspense } from 'react'
import { Pencil, RefreshCw, Check, X } from 'lucide-react'
import type { Message as IMessage } from '../api/types'
import { ToolCallCard } from './ToolCallCard'
import { CopyButton } from './CopyButton'
import { useChat } from '../hooks/useChat'
import { useStore } from '../store/store'

// Code-split the markdown renderer (react-markdown + highlight.js) so it isn't
// in the main bundle. Falls back to plain text until the chunk loads.
const Markdown = lazy(() => import('./Markdown').then((m) => ({ default: m.Markdown })))

function MD({ content }: { content: string }) {
  return (
    <Suspense fallback={<div className="whitespace-pre-wrap">{content}</div>}>
      <Markdown content={content} />
    </Suspense>
  )
}

interface Props {
  message: IMessage
  convId: string
  /** This is the final message in the conversation (enables regenerate). */
  isLast?: boolean
  /** This is the most recent user message (enables edit). */
  isLastUser?: boolean
}

export function Message({ message, convId, isLast = false, isLastUser = false }: Props) {
  const isUser = message.role === 'user'
  const { regenerate, editLastMessage } = useChat()
  const isStreaming = useStore((s) => s.streaming[convId] ?? false)
  const pendingApproval = useStore((s) => s.pendingApproval)
  const actionable = !isStreaming && !pendingApproval
  const [editing, setEditing] = useState(false)
  const [draft, setDraft] = useState('')

  /* ── System notice ─────────────────────────────────────────────────────── */
  if (message.role === 'system') {
    const raw = message.parts[0]?.type === 'text' ? message.parts[0].content : ''
    const newlineIdx = raw.indexOf('\n\n')
    const header = newlineIdx !== -1 ? raw.slice(0, newlineIdx) : null
    const body = newlineIdx !== -1 ? raw.slice(newlineIdx + 2) : raw

    return (
      <div className="my-5 animate-rise">
        <div className="brackets bg-cyan/[0.04] border border-cyan/20 px-4 py-3">
          <div className="font-mono text-[10px] tracking-[0.2em] mb-2 uppercase text-cyan/80">
            ⚡ {header ?? 'system'}
          </div>
          <div className="text-fg/80 text-[14px] leading-relaxed">
            <MD content={body} />
          </div>
        </div>
      </div>
    )
  }

  /* ── Operator (user) ───────────────────────────────────────────────────── */
  if (isUser) {
    const userText = message.parts.map((p) => (p.type === 'text' ? p.content : '')).join('')

    const startEdit = () => { setDraft(userText); setEditing(true) }
    const saveEdit = () => {
      const next = draft.trim()
      setEditing(false)
      if (next && next !== userText) editLastMessage(convId, next)
    }

    return (
      <div className="flex justify-end mb-7 animate-rise">
        <div className="max-w-[78%] group">
          <div className="flex items-center justify-end gap-1.5 mb-1.5 pr-1">
            <span className="font-mono text-[9px] tracking-[0.22em] text-amber/70 uppercase">operator</span>
            <span className="font-mono text-[11px] text-amber/70">▸</span>
          </div>

          {editing ? (
            <div className="bg-amber/[0.07] border border-amber/30 rounded-l-lg p-2">
              <textarea
                autoFocus
                value={draft}
                onChange={(e) => setDraft(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); saveEdit() }
                  if (e.key === 'Escape') setEditing(false)
                }}
                rows={Math.min(8, draft.split('\n').length + 1)}
                className="w-full bg-transparent text-fg text-[15px] resize-none outline-none leading-[1.6] px-2 py-1"
              />
              <div className="flex items-center justify-end gap-1.5 mt-1">
                <button onClick={() => setEditing(false)} title="Cancel (Esc)"
                  className="h-6 px-2 flex items-center gap-1 font-mono text-[10px] uppercase tracking-wider text-fg/40 hover:text-fg/70">
                  <X size={11} /> cancel
                </button>
                <button onClick={saveEdit} title="Save & resend (Enter)"
                  className="h-6 px-2 flex items-center gap-1 font-mono text-[10px] uppercase tracking-wider bg-amber text-black hover:bg-amber/90 rounded">
                  <Check size={11} /> resend
                </button>
              </div>
            </div>
          ) : (
            <>
              <div className="bg-amber/[0.07] border border-amber/20 border-r-2 border-r-amber/70 px-4 py-2.5
                              text-fg text-[15px] leading-[1.6] whitespace-pre-wrap break-words rounded-l-lg">
                {message.parts.map((p, i) =>
                  p.type === 'text' ? <span key={i}>{p.content}</span> : null
                )}
              </div>
              {isLastUser && actionable && (
                <div className="flex items-center justify-end mt-1 pr-1 opacity-60 hover:opacity-100 transition-opacity">
                  <button onClick={startEdit} title="Edit & resend"
                    className="h-6 px-2 flex items-center gap-1 font-mono text-[10px] uppercase tracking-wider text-fg/55 hover:text-amber">
                    <Pencil size={11} /> edit
                  </button>
                </div>
              )}
            </>
          )}
        </div>
      </div>
    )
  }

  /* ── Agent (assistant) ─────────────────────────────────────────────────── */
  return (
    <div className="mb-7 animate-rise">
      {/* Header rail */}
      <div className="flex items-center gap-2 mb-2">
        <span className="font-mono text-[11px] text-amber">◇</span>
        <span className="font-mono text-[10px] tracking-[0.22em] text-fg/40 uppercase">agent</span>
        <span className="flex-1 h-px bg-deck-line" />
      </div>

      {/* Content — indented under the rail */}
      <div className="pl-[18px] border-l border-deck-line ml-[5px] min-w-0 text-fg/90 text-[15px] leading-[1.72]">
        {message.parts.map((part, i) => {
          if (part.type === 'text') {
            return (
              <div key={i} className="break-words">
                <MD content={part.content} />
              </div>
            )
          }
          if (part.type === 'tool_call') {
            return <ToolCallCard key={part.call_id ?? i} part={part} />
          }
          return null
        })}

        {/* Phosphor caret while streaming */}
        {message.streaming && (
          <span className="inline-block w-[8px] h-[15px] bg-amber ml-0.5 align-middle animate-blink shadow-glow-amber" />
        )}

        {/* Action row — copy always; regenerate only on the final turn */}
        {!message.streaming && (
          <div className="mt-2 flex items-center gap-3 opacity-60 hover:opacity-100 transition-opacity">
            <CopyButton
              label="copy"
              text={() => message.parts.filter((p) => p.type === 'text').map((p: any) => p.content).join('\n\n')}
              className="h-6 px-2"
            />
            {isLast && actionable && (
              <button onClick={() => regenerate(convId)} title="Regenerate response"
                className="h-6 px-2 flex items-center gap-1 font-mono text-[10px] uppercase tracking-wider text-fg/55 hover:text-amber">
                <RefreshCw size={11} /> regenerate
              </button>
            )}
          </div>
        )}
      </div>
    </div>
  )
}
