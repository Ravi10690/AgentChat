/**
 * ToolCallCard — a tool-execution telemetry trace inside an agent message.
 *
 * States:
 *   running → cyan LED + live equalizer bars
 *   done    → green LED, click to expand input / output trace
 *   error   → red LED, expandable error trace
 */

import { useState } from 'react'
import { ChevronDown, ChevronRight } from 'lucide-react'
import type { MessagePartToolCall } from '../api/types'

interface Props {
  part: MessagePartToolCall
}

/* Tiny live equalizer shown while a tool runs */
function Equalizer() {
  return (
    <span className="flex items-end gap-px h-3" aria-hidden>
      {[0, 1, 2, 3].map((i) => (
        <span
          key={i}
          className="w-[2px] bg-cyan origin-bottom animate-bar"
          style={{ height: '100%', animationDelay: `${i * 0.12}s` }}
        />
      ))}
    </span>
  )
}

export function ToolCallCard({ part }: Props) {
  const [open, setOpen] = useState(false)
  const isRunning = part.status === 'running'
  const isError = part.is_error

  // Full literal classes so Tailwind's JIT keeps them
  const led = isRunning ? 'bg-cyan text-cyan' : isError ? 'bg-alert text-alert' : 'bg-live text-live'
  const borderCls = isError ? 'border-alert/25' : isRunning ? 'border-cyan/25' : 'border-deck-line'

  return (
    <div className={`my-2 border ${borderCls} bg-white/[0.02] text-[13px] overflow-hidden font-mono`}>
      {/* ── Header row ─────────────────────────────────────────────────────── */}
      <button
        className="flex items-center gap-2.5 w-full px-3 py-2 text-left hover:bg-white/[0.03] transition-colors disabled:cursor-default"
        onClick={() => !isRunning && setOpen((o) => !o)}
        disabled={isRunning}
      >
        {/* Status LED */}
        <span className={`led ${led} ${isRunning ? 'animate-led' : ''}`} />

        {/* TOOL marker + name */}
        <span className="text-white/25 text-[10px] tracking-widest shrink-0">TOOL</span>
        <span className={`flex-1 truncate text-[12.5px] ${
          isRunning ? 'text-cyan/90' : isError ? 'text-alert/90' : 'text-white/65'
        }`}>
          {part.name}
        </span>

        {/* Right: status / chevron */}
        {isRunning ? (
          <Equalizer />
        ) : (
          <>
            <span className={`text-[10px] tracking-wider ${isError ? 'text-alert/70' : 'text-live/70'}`}>
              {isError ? 'FAIL' : 'OK'}
            </span>
            <span className="text-white/25 shrink-0">
              {open ? <ChevronDown size={13} /> : <ChevronRight size={13} />}
            </span>
          </>
        )}
      </button>

      {/* ── Expandable trace ────────────────────────────────────────────────── */}
      {open && !isRunning && (
        <div className="border-t border-deck-line px-3 py-3 space-y-3 bg-void/40">
          {part.input && Object.keys(part.input).length > 0 && (
            <div>
              <div className="text-amber/60 text-[10px] uppercase tracking-[0.2em] mb-1.5">→ input</div>
              <pre className="text-white/65 text-[12px] whitespace-pre-wrap break-words max-h-48 overflow-auto leading-relaxed">
                {JSON.stringify(part.input, null, 2)}
              </pre>
            </div>
          )}

          {part.output !== undefined && (
            <div>
              <div className={`text-[10px] uppercase tracking-[0.2em] mb-1.5 ${
                isError ? 'text-alert/70' : 'text-live/70'
              }`}>
                {isError ? '✕ error' : '← output'}
              </div>
              <pre className={`text-[12px] whitespace-pre-wrap break-words max-h-64 overflow-auto leading-relaxed ${
                isError ? 'text-alert/80' : 'text-white/65'
              }`}>
                {part.output}
              </pre>
            </div>
          )}
        </div>
      )}
    </div>
  )
}
