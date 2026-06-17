/**
 * Message — a single entry in the deck log.
 *
 * Operator (user): right-aligned panel, amber accent, "OPERATOR" tag
 * Agent (assistant): left log entry under a "◇ AGENT" header rail
 * System: a console notice band
 */

import type { Message as IMessage } from '../api/types'
import { ToolCallCard } from './ToolCallCard'

interface Props {
  message: IMessage
}

export function Message({ message }: Props) {
  const isUser = message.role === 'user'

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
          <div className="text-white/75 text-[14px] leading-relaxed">
            <TextWithMarkdown content={body} />
          </div>
        </div>
      </div>
    )
  }

  /* ── Operator (user) ───────────────────────────────────────────────────── */
  if (isUser) {
    return (
      <div className="flex justify-end mb-7 animate-rise">
        <div className="max-w-[78%]">
          <div className="flex items-center justify-end gap-1.5 mb-1.5 pr-1">
            <span className="font-mono text-[9px] tracking-[0.22em] text-amber/70 uppercase">operator</span>
            <span className="font-mono text-[11px] text-amber/70">▸</span>
          </div>
          <div className="bg-amber/[0.07] border border-amber/20 border-r-2 border-r-amber/70 px-4 py-2.5
                          text-white text-[15px] leading-[1.6] whitespace-pre-wrap break-words rounded-l-lg">
            {message.parts.map((p, i) =>
              p.type === 'text' ? <span key={i}>{p.content}</span> : null
            )}
          </div>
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
        <span className="font-mono text-[10px] tracking-[0.22em] text-white/40 uppercase">agent</span>
        <span className="flex-1 h-px bg-deck-line" />
      </div>

      {/* Content — indented under the rail */}
      <div className="pl-[18px] border-l border-deck-line ml-[5px] min-w-0 text-white/90 text-[15px] leading-[1.72]">
        {message.parts.map((part, i) => {
          if (part.type === 'text') {
            return (
              <div key={i} className="whitespace-pre-wrap break-words">
                <TextWithMarkdown content={part.content} />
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
      </div>
    </div>
  )
}

/* ── Markdown renderer ───────────────────────────────────────────────────── */

function TextWithMarkdown({ content }: { content: string }) {
  if (!content) return null

  const codeBlockRe = /```(\w*)\n?([\s\S]*?)```/g
  const parts: React.ReactNode[] = []
  let lastIdx = 0
  let match: RegExpExecArray | null

  while ((match = codeBlockRe.exec(content)) !== null) {
    if (match.index > lastIdx) {
      parts.push(<InlineText key={lastIdx} text={content.slice(lastIdx, match.index)} />)
    }
    const lang = match[1]
    parts.push(
      <div key={match.index} className="my-3 overflow-hidden border border-deck-line bg-void/60">
        <div className="flex items-center gap-1.5 px-3 py-1.5 bg-white/[0.03] border-b border-deck-line">
          <span className="led bg-alert/70 w-2 h-2" />
          <span className="led bg-amber/70 w-2 h-2" />
          <span className="led bg-live/70 w-2 h-2" />
          <span className="ml-2 font-mono text-[10px] text-white/35 tracking-wider">{lang || 'sh'}</span>
        </div>
        <pre className="px-4 py-3 overflow-x-auto text-[12.5px] text-white/85 font-mono whitespace-pre leading-relaxed">
          <code>{match[2].replace(/\n$/, '')}</code>
        </pre>
      </div>
    )
    lastIdx = match.index + match[0].length
  }

  if (lastIdx < content.length) {
    parts.push(<InlineText key={lastIdx} text={content.slice(lastIdx)} />)
  }

  return <>{parts}</>
}

function InlineText({ text }: { text: string }) {
  const re = /(`[^`]+`|\*\*[^*]+\*\*|_[^_]+_)/g
  const parts: React.ReactNode[] = []
  let lastIdx = 0
  let match: RegExpExecArray | null
  let key = 0

  while ((match = re.exec(text)) !== null) {
    if (match.index > lastIdx) parts.push(text.slice(lastIdx, match.index))
    const token = match[1]
    if (token.startsWith('`')) {
      parts.push(
        <code key={key++} className="px-1.5 py-0.5 bg-amber/[0.1] border border-amber/15 rounded text-[13px] text-amber font-mono">
          {token.slice(1, -1)}
        </code>
      )
    } else if (token.startsWith('**')) {
      parts.push(<strong key={key++} className="font-semibold text-white">{token.slice(2, -2)}</strong>)
    } else {
      parts.push(<em key={key++} className="italic text-white/80">{token.slice(1, -1)}</em>)
    }
    lastIdx = match.index + token.length
  }

  if (lastIdx < text.length) parts.push(text.slice(lastIdx))
  return <>{parts}</>
}
