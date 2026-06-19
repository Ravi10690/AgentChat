import { useEffect } from 'react'
import { api } from './api/client'
import { useStore } from './store/store'
import { Sidebar } from './components/Sidebar'
import { ChatArea } from './components/ChatArea'
import { SettingsModal } from './components/SettingsModal'
import { Terminal, Globe, FolderTree, Cpu, Menu } from 'lucide-react'
import { useChat } from './hooks/useChat'

export default function App() {
  const activeConvId = useStore((s) => s.activeConvId)
  const hydrateProviders = useStore((s) => s.hydrateProviders)
  const sidebarOpen = useStore((s) => s.sidebarOpen)
  const setSidebarOpen = useStore((s) => s.setSidebarOpen)
  const theme = useStore((s) => s.theme)

  // Load the persisted model catalogue from the backend on startup
  useEffect(() => { hydrateProviders() }, [hydrateProviders])

  // Reflect the active theme on <html data-theme> so CSS vars switch
  useEffect(() => { document.documentElement.dataset.theme = theme }, [theme])

  return (
    <div className="relative flex h-screen w-screen bg-deck-canvas text-fg overflow-hidden">
      {/* Drifting scan sweep across the whole deck */}
      <div className="pointer-events-none fixed inset-x-0 top-0 h-px z-50 bg-gradient-to-r from-transparent via-amber/40 to-transparent animate-scan" />

      <Sidebar />

      {/* Mobile drawer backdrop */}
      {sidebarOpen && (
        <div
          onClick={() => setSidebarOpen(false)}
          className="fixed inset-0 z-30 bg-black/50 backdrop-blur-[1px] md:hidden"
        />
      )}

      <main className="relative z-10 flex-1 flex flex-col min-w-0 h-full overflow-hidden">
        {activeConvId ? <ChatArea convId={activeConvId} /> : <Standby />}
      </main>

      <SettingsModal />
    </div>
  )
}

/* ── Standby / boot console ──────────────────────────────────────────────── */

const PRESETS = [
  { icon: <Terminal size={14} />,   tag: 'code', label: 'Write code',     prompt: 'Help me write a Python function to...' },
  { icon: <Globe size={14} />,      tag: 'web',  label: 'Search the web', prompt: 'Search the web for the latest news on...' },
  { icon: <FolderTree size={14} />, tag: 'fs',   label: 'Read a file',    prompt: 'Read and summarize the file at...' },
  { icon: <Cpu size={14} />,        tag: 'task', label: 'Run a task',     prompt: 'Help me automate the task of...' },
]

function Standby() {
  const { addConversation, setActiveConvId, setMessages, setSidebarOpen } = useStore()
  const { sendMessage } = useChat()

  const boot = async (prompt?: string) => {
    const conv = await api.conversations.create()
    addConversation(conv)
    setActiveConvId(conv.id)
    setMessages(conv.id, [])
    if (prompt) await sendMessage(conv.id, prompt)
  }

  return (
    <div className="flex flex-col items-center justify-center h-full px-6 animate-boot">
      {/* Mobile: open sidebar */}
      <button
        onClick={() => setSidebarOpen(true)}
        className="icon-btn absolute top-3 left-3 md:hidden"
        title="Open sidebar"
      >
        <Menu size={18} />
      </button>
      <div className="w-full max-w-xl">
        {/* Status readout */}
        <div className="flex items-center gap-2 mb-5 font-mono text-[11px] tracking-wide">
          <span className="led bg-live text-live animate-led" />
          <span className="text-live/90">SYSTEM ONLINE</span>
          <span className="text-fg/25">·</span>
          <span className="text-fg/55">agent core ready · tools mounted</span>
        </div>

        {/* Wordmark */}
        <h1 className="font-mono font-bold text-5xl tracking-[0.04em] text-fg leading-none">
          AGENT<span className="text-amber text-glow-amber animate-blink">_</span>
        </h1>
        <p className="font-mono text-[13px] text-fg/60 mt-3 leading-relaxed">
          <span className="text-amber/80">❯</span> awaiting operator input. file&nbsp;·&nbsp;web&nbsp;·&nbsp;mcp connectors armed.
        </p>

        {/* Command presets */}
        <div className="mt-9 deck-label mb-2.5">// quick commands</div>
        <div className="grid grid-cols-2 gap-2">
          {PRESETS.map((p) => (
            <button
              key={p.tag}
              onClick={() => boot(p.prompt)}
              className="group brackets flex items-start gap-3 p-3.5 bg-deck-panel/60 border border-deck-line
                         hover:border-amber/35 hover:bg-amber/[0.04] text-left transition-all duration-150"
            >
              <span className="text-fg/45 group-hover:text-amber transition-colors mt-0.5 shrink-0">{p.icon}</span>
              <div className="min-w-0">
                <div className="flex items-center gap-2">
                  <span className="text-fg/80 text-[13px] font-medium group-hover:text-fg">{p.label}</span>
                  <span className="font-mono text-[9px] uppercase tracking-widest text-amber/60 bg-amber/[0.08] px-1 py-px rounded-sm">{p.tag}</span>
                </div>
                <div className="font-mono text-[11px] text-fg/45 mt-1 truncate">{p.prompt}</div>
              </div>
            </button>
          ))}
        </div>

        {/* Initialize */}
        <button
          onClick={() => boot()}
          className="mt-7 w-full flex items-center justify-center gap-2 py-3 font-mono text-[12px] tracking-[0.15em] uppercase
                     text-amber bg-amber/[0.07] border border-amber/30 hover:bg-amber/15 hover:shadow-glow-amber
                     transition-all duration-200"
        >
          <span className="led bg-amber text-amber animate-led" />
          Initialize Session
        </button>
      </div>
    </div>
  )
}
