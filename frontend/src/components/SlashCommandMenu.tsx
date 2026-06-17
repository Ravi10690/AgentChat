// frontend/src/components/SlashCommandMenu.tsx
import type { SlashCommand } from '../hooks/useSlashCommands'

interface Props {
  selectedIndex: number
  commands: SlashCommand[]  // pre-filtered by caller
  onSelect: (name: string) => void
}

export function SlashCommandMenu({ selectedIndex, commands, onSelect }: Props) {
  if (commands.length === 0) return null

  const clampedIndex = Math.min(selectedIndex, commands.length - 1)

  return (
    <div className="absolute bottom-full left-0 right-0 mb-1.5 bg-deck-panel2 border border-deck-line shadow-panel overflow-hidden z-50">
      <div className="deck-label px-3 py-1.5 border-b border-deck-line">// commands</div>
      {commands.map((cmd, i) => (
        <button
          key={cmd.name}
          onMouseDown={(e) => { e.preventDefault(); onSelect(cmd.name) }}
          className={`w-full flex items-center justify-between px-3 py-2 text-left text-sm transition-colors border-l-2 ${
            i === clampedIndex
              ? 'bg-amber/[0.1] border-l-amber text-amber'
              : 'border-l-transparent text-white/80 hover:bg-white/[0.04]'
          }`}
        >
          <span className="font-medium font-mono text-[12.5px]">
            <span className={i === clampedIndex ? 'text-amber/70' : 'text-white/30'}>/</span>{cmd.name}
          </span>
          <span className="text-white/40 text-[11px] font-mono truncate ml-3">{cmd.description}</span>
        </button>
      ))}
      <div className="px-3 py-1.5 font-mono text-white/25 text-[10px] tracking-wide border-t border-deck-line">
        <span className="text-amber/50">↑↓</span> navigate · <span className="text-amber/50">⏎</span> select · <span className="text-amber/50">esc</span> cancel
      </div>
    </div>
  )
}
