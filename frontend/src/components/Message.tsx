/**
 * Message — renders a single chat message.
 *
 * User:      right-aligned pill bubble, no avatar
 * Assistant: left-aligned full-width text, small bot icon prefix
 */

import { Bot } from 'lucide-react'
import type { Message as IMessage } from '../api/types'
import { ToolCallCard } from './ToolCallCard'

interface Props {
  message: IMessage
}

export function Message({ message }: Props) {
  const isUser = message.role === 'user'

  /* ── System message ────────────────────────────────────────────────────── */
  if (message.role === 'system') {
    const raw = message.parts[0]?.type === 'text' ? message.parts[0].content : ''
    const newlineIdx = raw.indexOf('\n\n')
    const header = newlineIdx !== -1 ? raw.slice(0, newlineIdx) : null
    const body = newlineIdx !== -1 ? raw.slice(newlineIdx + 2) : raw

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

  /* ── User message ──────────────────────────────────────────────────────── */
  if (isUser) {
    return (
      <div className="flex justify-end mb-6">
        <div className="max-w-[75%] bg-msg-user rounded-[20px] rounded-tr-[6px] px-5 py-3 text-white text-[15px] leading-[1.65] whitespace-pre-wrap break-words">
          {message.parts.map((p, i) =>
            p.type === 'text' ? <span key={i}>{p.content}</span> : null
          )}
        </div>
      </div>
    )
  }

  /* ── Assistant message ─────────────────────────────────────────────────── */
  return (
    <div className="flex gap-3 mb-6">
      {/* Small bot icon */}
      <div className="shrink-0 w-7 h-7 rounded-full bg-accent/20 border border-accent/25 flex items-center justify-center mt-0.5">
        <Bot size={14} className="text-accent" strokeWidth={1.75} />
      </div>

      {/* Content */}
      <div className="flex-1 min-w-0 text-white/90 text-[15px] leading-[1.7]">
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

        {/* Blinking cursor while streaming */}
        {message.streaming && (
          <span className="inline-block w-[2px] h-[16px] bg-white/50 animate-pulse ml-0.5 align-middle rounded-full" />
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
      <div key={match.index} className="my-3 rounded-xl overflow-hidden border border-white/10">
        {lang && (
          <div className="px-4 py-1.5 bg-white/5 text-white/40 text-xs font-mono border-b border-white/10">
            {lang}
          </div>
        )}
        <pre className="px-4 py-3 bg-black/30 overflow-x-auto text-[13px] text-white/85 font-mono whitespace-pre leading-relaxed">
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
        <code key={key++} className="px-1.5 py-0.5 bg-white/10 rounded-md text-[13px] text-white/85 font-mono">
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
