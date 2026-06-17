import { useEffect, useRef, useState } from 'react'
import { ChevronDown } from 'lucide-react'
import { useStore } from '../store/store'
import type { ModelRef } from '../config/models'

export function getModelLabel(ref: ModelRef, providers?: ReturnType<typeof useStore.getState>['providers']): string {
  const list = providers ?? useStore.getState().providers
  const p = list.find((p) => p.id === ref.provider)
  return p?.models.find((m) => m.id === ref.model)?.label ?? ref.model
}

export function getProviderColor(ref: ModelRef, providers?: ReturnType<typeof useStore.getState>['providers']): string {
  const list = providers ?? useStore.getState().providers
  return list.find((p) => p.id === ref.provider)?.color ?? '#666'
}

/* ── Component ───────────────────────────────────────────────────────────── */

export function ModelSelector() {
  const { selectedModel, setSelectedModel, providers } = useStore()
  const [open, setOpen] = useState(false)
  const ref = useRef<HTMLDivElement>(null)

  useEffect(() => {
    const handler = (e: MouseEvent) => {
      if (ref.current && !ref.current.contains(e.target as Node)) setOpen(false)
    }
    document.addEventListener('mousedown', handler)
    return () => document.removeEventListener('mousedown', handler)
  }, [])

  const label = getModelLabel(selectedModel, providers)
  const dotColor = getProviderColor(selectedModel, providers)

  return (
    <div ref={ref} className="relative">
      <button
        type="button"
        onClick={() => setOpen((o) => !o)}
        className="flex items-center gap-1.5 px-2.5 py-1.5 rounded-md bg-white/[0.03] hover:bg-amber/[0.06] border border-deck-line hover:border-amber/25 text-white/55 hover:text-white/85 font-mono text-[11px] transition-all duration-150 select-none"
      >
        <span className="led shrink-0" style={{ background: dotColor, color: dotColor }} />
        <span className="truncate max-w-[130px]">{label}</span>
        <ChevronDown size={11} className={`text-white/25 transition-transform duration-150 shrink-0 ${open ? 'rotate-180' : ''}`} />
      </button>

      {open && (
        <div className="absolute bottom-full mb-2 left-0 z-50 w-56 bg-deck-panel2 border border-deck-line shadow-panel overflow-hidden">
          <div className="deck-label px-3 py-2 border-b border-deck-line">// select model</div>
          {providers.map((provider, pi) => (
            <div key={provider.id}>
              <div className={`flex items-center gap-2 px-3 py-2 ${pi > 0 ? 'border-t border-deck-line' : ''}`}>
                <span className="led shrink-0" style={{ background: provider.color, color: provider.color }} />
                <span className="font-mono text-[10px] uppercase tracking-widest text-white/35 font-semibold">{provider.label}</span>
              </div>
              {provider.models.map((model) => {
                const isSelected = selectedModel.provider === provider.id && selectedModel.model === model.id
                return (
                  <button
                    key={model.id}
                    type="button"
                    onClick={() => { setSelectedModel({ provider: provider.id, model: model.id }); setOpen(false) }}
                    className={`w-full text-left px-4 py-1.5 font-mono text-[12px] transition-colors ${isSelected ? 'text-amber bg-amber/[0.08]' : 'text-white/50 hover:text-white/85 hover:bg-white/[0.04]'}`}
                  >
                    <span className="flex items-center gap-2">
                      <span className={isSelected ? 'text-amber' : 'text-white/20 pl-0'}>{isSelected ? '❯' : ' '}</span>
                      <span>{model.label}</span>
                    </span>
                  </button>
                )
              })}
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
