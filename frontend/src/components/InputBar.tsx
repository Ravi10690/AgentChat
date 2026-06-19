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
import { ArrowUp, Square } from 'lucide-react'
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
  const { sendMessage, stopStreaming } = useChat()
  const { commands, dispatch } = useSlashCommands(convId)

  const disabled = isStreaming || !!pendingApproval
  const canSend = text.trim().length > 0 && !disabled

  const showMenu = text.startsWith('/') && !disabled
  const menuQuery = showMenu ? text.slice(1) : ''
  const filteredCommands = commands.filter(c => c.name.startsWith(menuQuery.toLowerCase()))

  const selectCommand = useCallback((name: string) => {
    setText('')
    setMenuIndex(0)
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
        setMenuIndex(0)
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
    ? 'authorization required above…'
    : isStreaming
    ? 'agent processing…'
    : 'type a command or message…'

  return (
    <div className="px-4 pb-4 pt-2">
      <div className="relative">
        {showMenu && filteredCommands.length > 0 && (
          <SlashCommandMenu
            selectedIndex={menuIndex}
            commands={filteredCommands}
            onSelect={selectCommand}
          />
        )}
        <div
          className={`flex flex-col bg-deck-panel border transition-all duration-150 ${
            disabled
              ? 'border-deck-line opacity-75'
              : 'border-white/12 hover:border-amber/30 focus-within:border-amber/55 focus-within:shadow-glow-amber'
          }`}
        >
          {/* Prompt row */}
          <div className="flex items-stretch">
            <span className={`pl-3.5 pt-3.5 font-mono text-[15px] select-none shrink-0 ${
              isStreaming ? 'text-cyan animate-led' : 'text-amber'
            }`}>
              ❯
            </span>
            <textarea
              ref={textareaRef}
              value={text}
              onChange={handleChange}
              onKeyDown={onKeyDown}
              disabled={disabled}
              placeholder={placeholder}
              rows={1}
              className="w-full bg-transparent text-white text-[15px] placeholder-white/40 resize-none outline-none leading-relaxed px-2.5 pt-3.5 pb-2 min-h-[52px] max-h-[220px] overflow-y-auto"
            />
          </div>

          {/* Bottom action row */}
          <div className="flex items-center justify-between px-2.5 pb-2.5 pt-1">
            {/* Left: model selector */}
            <div className="flex items-center gap-2">
              <ModelSelector />
            </div>

            {/* Right: keycap send / stop */}
            <button
              onClick={isStreaming ? () => stopStreaming(convId) : submit}
              disabled={!canSend && !isStreaming}
              title={isStreaming ? 'Stop generating' : 'Send (Enter)'}
              className={`h-8 px-3 flex items-center gap-1.5 font-mono text-[11px] tracking-wider uppercase rounded-md shrink-0 transition-all duration-150 ${
                isStreaming
                  ? 'bg-alert/15 text-alert hover:bg-alert/25 cursor-pointer'
                  : canSend
                  ? 'bg-amber text-black hover:bg-amber/90 shadow-glow-amber'
                  : 'bg-white/[0.06] text-white/25 cursor-not-allowed'
              }`}
            >
              {isStreaming ? (
                <>
                  stop <Square size={11} strokeWidth={2.5} className="fill-current" />
                </>
              ) : (
                <>
                  send <ArrowUp size={13} strokeWidth={2.5} />
                </>
              )}
            </button>
          </div>
        </div>
      </div>

      <p className="text-center font-mono text-white/40 text-[10px] tracking-wide mt-2 select-none">
        agent may err · verify critical output · <span className="text-amber/40">enter</span> to transmit · <span className="text-amber/40">/</span> for commands
      </p>
    </div>
  )
}
