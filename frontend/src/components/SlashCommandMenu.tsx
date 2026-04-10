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
    <div className="absolute bottom-full left-0 right-0 mb-1 bg-[#1e1e30] border border-white/20 rounded-xl overflow-hidden shadow-2xl z-50">
      <div className="px-3 py-1 text-white/30 text-[10px] tracking-widest border-b border-white/10 uppercase">
        Commands
      </div>
      {commands.map((cmd, i) => (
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
