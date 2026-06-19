/**
 * ChatHeader — telemetry strip across the top of the deck.
 *
 * Shows: session title · live status · context meter (+ compact) · tool quick-access
 */

import { Plug, Wrench, Key, Minimize2, Menu } from 'lucide-react'
import { useStore } from '../store/store'
import { api } from '../api/client'
import { useState } from 'react'

interface Props { convId: string }

/* Segmented context gauge — ████████░░ */
function CtxMeter({ pct }: { pct: number }) {
  const segs = 10
  const filled = Math.round((pct / 100) * segs)
  const color = pct > 80 ? 'bg-alert' : pct > 60 ? 'bg-amber' : 'bg-live'
  return (
    <div className="flex items-center gap-px" title={`context ${pct}%`}>
      {Array.from({ length: segs }).map((_, i) => (
        <span
          key={i}
          className={`w-[3px] h-3 rounded-[1px] transition-colors ${i < filled ? color : 'bg-fg/10'}`}
        />
      ))}
    </div>
  )
}

export function ChatHeader({ convId }: Props) {
  const conversations = useStore((s) => s.conversations)
  const { tokenStats, setTokenStats, streaming, openSettings, setSidebarOpen } = useStore()
  const [compacting, setCompacting] = useState(false)

  const conv  = conversations.find((c) => c.id === convId)
  const title = conv?.title ?? 'New session'
  const stats = tokenStats[convId]
  const pct   = stats ? Math.round(stats.usage_pct) : 0
  const isStreaming = streaming[convId] ?? false

  const compact = async () => {
    setCompacting(true)
    try {
      await api.conversations.compact(convId)
      setTokenStats(convId, await api.conversations.tokens(convId))
    } finally { setCompacting(false) }
  }

  const pctColor = pct > 80 ? 'text-alert' : pct > 60 ? 'text-amber' : 'text-fg/40'

  return (
    <div className="flex items-center justify-between px-4 h-12 border-b border-deck-line bg-deck-canvas/80 backdrop-blur-sm shrink-0">
      {/* Session identity */}
      <div className="flex items-center gap-2 min-w-0">
        <button onClick={() => setSidebarOpen(true)} className="icon-btn w-7 h-7 md:hidden -ml-1" title="Open sidebar">
          <Menu size={16} />
        </button>
        <span className={`led ${isStreaming ? 'bg-cyan text-cyan animate-led' : 'bg-live text-live'}`} />
        <span className="font-mono text-[10px] text-fg/45 tracking-wider shrink-0">SES//</span>
        <span className="text-fg/70 text-[13px] font-medium truncate max-w-[40vw] select-none">{title}</span>
        {isStreaming && (
          <span className="font-mono text-[10px] text-cyan/80 tracking-wider shrink-0 animate-led">· processing</span>
        )}
      </div>

      {/* Right controls */}
      <div className="flex items-center gap-1">
        {stats && (
          <div className="flex items-center gap-2 mr-2 px-2 py-1 rounded-md bg-fg/[0.02] border border-deck-line">
            <span className="font-mono text-[10px] text-fg/25 tracking-wider">CTX</span>
            <CtxMeter pct={pct} />
            <span className={`font-mono text-[11px] tabular-nums ${pctColor}`}>{pct}%</span>
            {pct > 60 && (
              <button
                onClick={compact}
                disabled={compacting || isStreaming}
                className="flex items-center gap-1 font-mono text-[10px] text-amber/70 hover:text-amber transition-colors disabled:opacity-40 ml-0.5"
                title="Compact context"
              >
                <Minimize2 size={11} />
                {compacting ? 'compacting…' : 'compact'}
              </button>
            )}
          </div>
        )}

        <button onClick={() => openSettings('mcp')}         className="icon-btn" title="MCP Connectors"><Plug   size={14} /></button>
        <button onClick={() => openSettings('tools')}       className="icon-btn" title="Available Tools"><Wrench size={14} /></button>
        <button onClick={() => openSettings('permissions')} className="icon-btn" title="Session Permissions"><Key  size={14} /></button>
      </div>
    </div>
  )
}
