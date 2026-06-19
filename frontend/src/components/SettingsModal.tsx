import { useEffect, useState } from 'react'
import {
  X, Bot, Plug, Wrench, Key, Settings,
  Plus, Trash2, ChevronDown, ChevronRight, Zap, Globe, FileText, Cpu, Cable,
  Sun, Moon,
} from 'lucide-react'
import { api } from '../api/client'
import { useStore } from '../store/store'
import type { SettingsTab } from '../store/store'
import type { Tool } from '../api/types'
import { ModelsTab } from './ModelsTab'
import { ConnectorsTab } from './ConnectorsTab'

const TABS: { id: SettingsTab; label: string; icon: React.ReactNode }[] = [
  { id: 'general',     label: 'General',        icon: <Settings size={14} /> },
  { id: 'models',      label: 'Models',         icon: <Cpu size={14} /> },
  { id: 'connectors',  label: 'Connectors',     icon: <Cable size={14} /> },
  { id: 'mcp',         label: 'MCP Connectors', icon: <Plug size={14} /> },
  { id: 'tools',       label: 'Tools',          icon: <Wrench size={14} /> },
  { id: 'permissions', label: 'Permissions',    icon: <Key size={14} /> },
]

export function SettingsModal() {
  const { showSettings, settingsTab, setShowSettings, setSettingsTab } = useStore()
  if (!showSettings) return null

  return (
    <>
      <div className="fixed inset-0 z-50 bg-black/60 backdrop-blur-sm" onClick={() => setShowSettings(false)} />
      <div className="fixed inset-0 z-50 flex items-center justify-center p-6 pointer-events-none">
        <div className="pointer-events-auto w-full max-w-3xl h-[580px] bg-modal-bg rounded-2xl border border-fg/[0.09] shadow-2xl flex overflow-hidden">

          {/* Left sidebar */}
          <div className="w-52 border-r border-fg/[0.07] flex flex-col p-3 shrink-0 bg-black/20">
            <div className="flex items-center gap-2.5 px-3 py-2.5 mb-2">
              <div className="w-6 h-6 rounded-lg bg-accent/20 flex items-center justify-center shrink-0">
                <Bot size={13} className="text-accent" />
              </div>
              <span className="text-fg font-semibold text-sm">Settings</span>
            </div>
            <nav className="space-y-0.5">
              {TABS.map((tab) => (
                <button
                  key={tab.id}
                  onClick={() => setSettingsTab(tab.id)}
                  className={`settings-tab ${settingsTab === tab.id ? 'active' : ''}`}
                >
                  <span className="opacity-60">{tab.icon}</span>
                  {tab.label}
                </button>
              ))}
            </nav>
          </div>

          {/* Content area */}
          <div className="flex-1 flex flex-col overflow-hidden">
            <div className="flex items-center justify-between px-5 py-4 border-b border-fg/[0.07] shrink-0">
              <h2 className="text-fg font-semibold text-[15px]">
                {TABS.find((t) => t.id === settingsTab)?.label}
              </h2>
              <button onClick={() => setShowSettings(false)} className="icon-btn">
                <X size={15} />
              </button>
            </div>
            <div className="flex-1 overflow-y-auto">
              {settingsTab === 'general'     && <GeneralTab />}
              {settingsTab === 'models'      && <ModelsTab />}
              {settingsTab === 'connectors'  && <ConnectorsTab />}
              {settingsTab === 'mcp'         && <MCPTab />}
              {settingsTab === 'tools'       && <ToolsTab />}
              {settingsTab === 'permissions' && <PermissionsTab />}
            </div>
          </div>
        </div>
      </div>
    </>
  )
}

/* ── General Tab ─────────────────────────────────────────────────────────── */

function GeneralTab() {
  const caps = [
    { icon: <FileText size={14} />, label: 'Read, write, edit files on the filesystem' },
    { icon: <Globe size={14} />,    label: 'Web search via DuckDuckGo + Tavily fallback' },
    { icon: <Plug size={14} />,     label: 'MCP server connectors for extended tools' },
    { icon: <Zap size={14} />,      label: 'Human-in-the-loop tool approval flow' },
  ]
  return (
    <div className="p-5 space-y-4">
      <AppearanceCard />
      <div className="rounded-xl border border-fg/[0.08] bg-fg/[0.03] p-4">
        <div className="flex items-center gap-3 mb-4">
          <div className="w-10 h-10 rounded-xl bg-accent/15 border border-accent/20 flex items-center justify-center">
            <Bot size={19} className="text-accent" />
          </div>
          <div>
            <div className="text-fg font-semibold text-sm">Agent Chatbot</div>
            <div className="text-fg/40 text-xs mt-0.5">LangGraph-powered AI agent</div>
          </div>
        </div>
        <div className="space-y-2.5">
          <InfoRow label="Backend"  value="FastAPI + LangGraph" />
          <InfoRow label="Frontend" value="React 18 + Vite + Tailwind" />
          <InfoRow label="Status"   value="Running" cls="text-emerald-400" />
        </div>
      </div>
      <div className="rounded-xl border border-fg/[0.08] bg-fg/[0.03] p-4">
        <p className="text-fg/35 text-[10px] uppercase tracking-widest font-semibold mb-3">Capabilities</p>
        <div className="space-y-2.5">
          {caps.map((c) => (
            <div key={c.label} className="flex items-start gap-3 text-fg/55 text-sm">
              <span className="text-fg/25 mt-0.5 shrink-0">{c.icon}</span>
              {c.label}
            </div>
          ))}
        </div>
      </div>
    </div>
  )
}

function AppearanceCard() {
  const theme = useStore((s) => s.theme)
  const setTheme = useStore((s) => s.setTheme)
  const opts = [
    { id: 'dark' as const, label: 'Dark', icon: <Moon size={13} /> },
    { id: 'light' as const, label: 'Light', icon: <Sun size={13} /> },
  ]
  return (
    <div className="rounded-xl border border-fg/[0.08] bg-fg/[0.03] p-4">
      <p className="text-fg/35 text-[10px] uppercase tracking-widest font-semibold mb-3">Appearance</p>
      <div className="flex items-center justify-between">
        <span className="text-fg/65 text-sm">Theme</span>
        <div className="flex items-center gap-1 p-0.5 rounded-lg border border-fg/[0.08] bg-fg/[0.03]">
          {opts.map((o) => (
            <button
              key={o.id}
              onClick={() => setTheme(o.id)}
              className={`flex items-center gap-1.5 px-3 py-1.5 rounded-md font-mono text-[11px] uppercase tracking-wider transition-colors ${
                theme === o.id ? 'bg-amber text-black' : 'text-fg/50 hover:text-fg/80'
              }`}
            >
              {o.icon} {o.label}
            </button>
          ))}
        </div>
      </div>
    </div>
  )
}

function InfoRow({ label, value, cls = 'text-fg/65' }: { label: string; value: string; cls?: string }) {
  return (
    <div className="flex items-center justify-between text-sm">
      <span className="text-fg/35">{label}</span>
      <span className={cls}>{value}</span>
    </div>
  )
}

/* ── MCP Tab ─────────────────────────────────────────────────────────────── */

function MCPTab() {
  const { mcpServers, setMcpServers } = useStore()
  const [name, setName] = useState('')
  const [command, setCommand] = useState('')
  const [args, setArgs] = useState('')
  const [remoteUrl, setRemoteUrl] = useState('')
  const [remoteToken, setRemoteToken] = useState('')
  const [remoteTransport, setRemoteTransport] = useState<'http' | 'sse'>('http')
  const [mode, setMode] = useState<'local' | 'remote'>('local')
  const [adding, setAdding] = useState(false)
  const [error, setError] = useState('')
  const [showForm, setShowForm] = useState(false)
  const [expanded, setExpanded] = useState<Record<string, boolean>>({})

  useEffect(() => { api.mcp.list().then(setMcpServers).catch(console.error) }, [setMcpServers])

  const resetForm = () => {
    setName(''); setCommand(''); setArgs(''); setRemoteUrl(''); setRemoteToken('')
    setMode('local'); setShowForm(false); setError('')
  }

  const addServer = async () => {
    if (!name.trim()) { setError('Name is required'); return }
    if (mode === 'local' && !command.trim()) { setError('Command is required'); return }
    if (mode === 'remote' && !remoteUrl.trim()) { setError('URL is required'); return }
    setAdding(true); setError('')
    try {
      if (mode === 'remote') {
        await api.mcp.addRemote(name.trim(), remoteUrl.trim(), remoteToken.trim(), remoteTransport)
      } else {
        await api.mcp.add(name.trim(), command.trim(), args.trim().split(/\s+/).filter(Boolean))
      }
      setMcpServers(await api.mcp.list())
      resetForm()
    } catch (e: any) { setError(e.message ?? 'Failed to add server') }
    finally { setAdding(false) }
  }

  const removeServer = async (n: string) => {
    try { await api.mcp.remove(n); setMcpServers(mcpServers.filter((s) => s.name !== n)) }
    catch (e: any) { setError(e.message) }
  }

  const POPULAR = [
    ['github',      'npx', '@modelcontextprotocol/server-github'],
    ['filesystem',  'npx', '@modelcontextprotocol/server-filesystem ~/Documents'],
    ['brave-search','npx', '@modelcontextprotocol/server-brave-search'],
  ] as const

  return (
    <div className="p-5 space-y-3">
      <p className="text-fg/40 text-sm leading-relaxed">
        Connect MCP servers to extend the agent with new tools and data sources.
      </p>
      {mcpServers.length === 0 && !showForm && (
        <p className="text-fg/20 text-sm text-center py-4">No connectors yet</p>
      )}
      {mcpServers.map((s) => (
        <div key={s.name} className="rounded-xl border border-fg/[0.08] bg-fg/[0.03] overflow-hidden">
          <div className="flex items-center gap-3 px-4 py-3">
            <button onClick={() => setExpanded((e) => ({ ...e, [s.name]: !e[s.name] }))} className="text-fg/30 hover:text-fg/60 transition-colors">
              {expanded[s.name] ? <ChevronDown size={13} /> : <ChevronRight size={13} />}
            </button>
            <div className="w-2 h-2 rounded-full bg-emerald-500 shrink-0" />
            <span className="flex-1 text-fg text-sm font-medium truncate">{s.name}</span>
            <span className="text-fg/30 text-xs shrink-0">{s.tool_count} tools</span>
            <button onClick={() => removeServer(s.name)} className="icon-btn w-7 h-7 text-fg/25 hover:text-red-400"><Trash2 size={13} /></button>
          </div>
          {expanded[s.name] && (
            <div className="border-t border-fg/[0.07] px-4 py-3">
              {s.url
                ? <code className="text-fg/30 text-xs font-mono">{s.url}</code>
                : <code className="text-fg/30 text-xs font-mono">{s.command} {s.args.join(' ')}</code>
              }
              {s.tool_names.length > 0 && (
                <div className="flex flex-wrap gap-1.5 mt-2">
                  {s.tool_names.map((t) => <span key={t} className="text-[11px] bg-fg/[0.08] text-fg/50 px-2 py-0.5 rounded-full font-mono">{t}</span>)}
                </div>
              )}
            </div>
          )}
        </div>
      ))}
      {!showForm ? (
        <button onClick={() => setShowForm(true)} className="w-full flex items-center justify-center gap-2 py-2.5 rounded-xl border border-dashed border-fg/[0.12] text-fg/35 hover:text-fg/65 hover:border-fg/25 text-sm transition-colors">
          <Plus size={14} /> Add Connector
        </button>
      ) : (
        <div className="rounded-xl border border-fg/[0.1] bg-fg/[0.03] p-4 space-y-2.5">
          {/* Mode toggle */}
          <div className="flex rounded-lg overflow-hidden border border-fg/[0.08] text-xs">
            <button
              onClick={() => setMode('local')}
              className={`flex-1 py-1.5 transition-colors ${mode === 'local' ? 'bg-accent/20 text-accent' : 'text-fg/35 hover:text-fg/60'}`}
            >
              Local (stdio)
            </button>
            <button
              onClick={() => setMode('remote')}
              className={`flex-1 py-1.5 transition-colors ${mode === 'remote' ? 'bg-violet-500/20 text-violet-400' : 'text-fg/35 hover:text-fg/60'}`}
            >
              Remote (SSE)
            </button>
          </div>
          <input className="input-field" placeholder="Name (e.g. my-server)" value={name} onChange={(e) => setName(e.target.value)} />
          {mode === 'local' ? (
            <>
              <input className="input-field" placeholder="Command (e.g. npx)" value={command} onChange={(e) => setCommand(e.target.value)} />
              <input className="input-field" placeholder="Args (e.g. @modelcontextprotocol/server-github)" value={args} onChange={(e) => setArgs(e.target.value)} />
            </>
          ) : (
            <>
              <input className="input-field" placeholder="URL (e.g. https://my-server.com/mcp)" value={remoteUrl} onChange={(e) => setRemoteUrl(e.target.value)} />
              <input className="input-field" placeholder="Bearer token (optional, for private servers)" type="password" value={remoteToken} onChange={(e) => setRemoteToken(e.target.value)} />
              <div className="flex rounded-lg overflow-hidden border border-fg/[0.08] text-xs">
                <button onClick={() => setRemoteTransport('http')} className={`flex-1 py-1.5 transition-colors ${remoteTransport === 'http' ? 'bg-violet-500/20 text-violet-400' : 'text-fg/35 hover:text-fg/60'}`}>
                  Streamable HTTP (modern)
                </button>
                <button onClick={() => setRemoteTransport('sse')} className={`flex-1 py-1.5 transition-colors ${remoteTransport === 'sse' ? 'bg-violet-500/20 text-violet-400' : 'text-fg/35 hover:text-fg/60'}`}>
                  SSE (legacy)
                </button>
              </div>
            </>
          )}
          {error && <p className="text-red-400 text-xs">{error}</p>}
          <div className="flex gap-2">
            <button onClick={addServer} disabled={adding} className="flex-1 py-2 rounded-lg bg-accent hover:bg-accent/90 text-fg text-sm font-medium transition-colors disabled:opacity-50">
              {adding ? 'Connecting…' : 'Connect'}
            </button>
            <button onClick={resetForm} className="py-2 px-4 rounded-lg bg-fg/[0.06] hover:bg-fg/[0.1] text-fg/55 text-sm transition-colors">
              Cancel
            </button>
          </div>
          {mode === 'local' && (
            <div className="pt-1 border-t border-fg/[0.07]">
              <p className="text-fg/25 text-xs mb-2">Popular connectors:</p>
              {POPULAR.map(([n, cmd, a]) => (
                <button key={n} onClick={() => { setName(n); setCommand(cmd); setArgs(a) }} className="block w-full text-left text-fg/30 hover:text-fg/60 text-xs py-0.5 font-mono transition-colors">
                  {n}
                </button>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  )
}

/* ── Tools Tab ───────────────────────────────────────────────────────────── */

function ToolsTab() {
  const { tools, setTools } = useStore()
  useEffect(() => { api.tools.list().then(setTools).catch(console.error) }, [setTools])
  const builtin = tools.filter((t) => t.source === 'builtin')
  const mcp = tools.filter((t) => t.source === 'mcp')
  return (
    <div className="p-5 space-y-5">
      <ToolGroup label="Built-in" tools={builtin} />
      {mcp.length > 0 && <ToolGroup label="MCP" tools={mcp} />}
      {tools.length === 0 && <p className="text-fg/25 text-sm text-center py-4">Loading tools…</p>}
    </div>
  )
}

function ToolGroup({ label, tools }: { label: string; tools: Tool[] }) {
  if (!tools.length) return null
  return (
    <div>
      <p className="text-fg/30 text-[10px] uppercase tracking-widest font-semibold mb-2">{label}</p>
      <div className="space-y-1.5">
        {tools.map((t) => (
          <div key={t.name} className="rounded-xl border border-fg/[0.08] bg-fg/[0.03] px-4 py-2.5">
            <div className="text-fg/80 text-xs font-mono mb-0.5">{t.name}</div>
            <div className="text-fg/35 text-xs leading-relaxed">{t.description}</div>
          </div>
        ))}
      </div>
    </div>
  )
}

/* ── Permissions Tab ─────────────────────────────────────────────────────── */

function PermissionsTab() {
  const { activeConvId } = useStore()
  const [permissions, setPermissions] = useState<string[]>([])

  useEffect(() => {
    if (!activeConvId) return
    api.conversations.permissions(activeConvId).then((r) => setPermissions(r.permissions)).catch(console.error)
  }, [activeConvId])

  const revoke = async (tool: string) => {
    if (!activeConvId) return
    await api.conversations.revokePermission(activeConvId, tool)
    setPermissions((p) => p.filter((t) => t !== tool))
  }

  if (!activeConvId) return <div className="p-5 text-fg/30 text-sm">Open a conversation to manage its permissions.</div>

  return (
    <div className="p-5 space-y-3">
      <p className="text-fg/40 text-sm leading-relaxed">
        Tools approved with "Remember for session" run without prompting until revoked.
      </p>
      {permissions.length === 0 ? (
        <p className="text-fg/20 text-sm text-center py-4">No session permissions granted</p>
      ) : (
        <div className="space-y-1.5">
          {permissions.map((tool) => (
            <div key={tool} className="flex items-center gap-3 rounded-xl border border-fg/[0.08] bg-fg/[0.03] px-4 py-2.5">
              <div className="w-1.5 h-1.5 rounded-full bg-blue-400 shrink-0" />
              <span className="flex-1 text-fg/75 text-sm font-mono truncate">{tool}</span>
              <button onClick={() => revoke(tool)} className="icon-btn w-7 h-7 text-fg/25 hover:text-red-400" title="Revoke">
                <Trash2 size={13} />
              </button>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
