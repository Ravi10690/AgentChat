import { useEffect, useMemo, useState } from 'react'
import {
  SquarePen, Trash2, Pencil, Check, X,
  PanelLeftClose, PanelLeftOpen, Settings, Plug,
} from 'lucide-react'
import { api } from '../api/client'
import { useStore } from '../store/store'
import type { Conversation } from '../api/types'

/* ── Date group helpers ──────────────────────────────────────────────────── */

const GROUP_ORDER = ['Today', 'Yesterday', 'Previous 7 days', 'Previous 30 days', 'Older']

function getGroup(ts: number): string {
  const ms = ts > 1e12 ? ts : ts * 1000   // handle both ms and seconds
  const age = Date.now() - ms
  if (age < 86_400_000)      return 'Today'
  if (age < 172_800_000)     return 'Yesterday'
  if (age < 604_800_000)     return 'Previous 7 days'
  if (age < 2_592_000_000)   return 'Previous 30 days'
  return 'Older'
}

/* ── Main component ──────────────────────────────────────────────────────── */

export function Sidebar() {
  const {
    conversations, activeConvId,
    setConversations, addConversation, removeConversation, renameConversation,
    setActiveConvId, setMessages, openSettings, sidebarOpen, setSidebarOpen,
  } = useStore()

  const [collapsed, setCollapsed] = useState(false)
  const [editingId, setEditingId] = useState<string | null>(null)
  const [editValue, setEditValue] = useState('')
  const [loadingList, setLoadingList] = useState(true)

  useEffect(() => {
    api.conversations.list().then(setConversations).catch(console.error)
      .finally(() => setLoadingList(false))
  }, [setConversations])

  const newChat = async () => {
    const conv = await api.conversations.create()
    addConversation(conv)
    setActiveConvId(conv.id)
    setMessages(conv.id, [])
    setSidebarOpen(false)  // close drawer on mobile
  }

  const selectConv = async (conv: Conversation) => {
    setSidebarOpen(false)  // close drawer on mobile
    if (activeConvId === conv.id) return
    setActiveConvId(conv.id)
    try { setMessages(conv.id, await api.conversations.messages(conv.id)) }
    catch (e) { console.error(e) }
  }

  const deleteConv = async (e: React.MouseEvent, id: string) => {
    e.stopPropagation()
    await api.conversations.delete(id)
    removeConversation(id)
  }

  const startEdit = (e: React.MouseEvent, conv: Conversation) => {
    e.stopPropagation()
    setEditingId(conv.id)
    setEditValue(conv.title)
  }

  const saveEdit = async (id: string) => {
    if (!editValue.trim()) return
    await api.conversations.rename(id, editValue.trim())
    renameConversation(id, editValue.trim())
    setEditingId(null)
  }

  // Group conversations by recency
  const groups = useMemo(() => {
    const map = new Map<string, Conversation[]>()
    for (const conv of conversations) {
      const g = getGroup(conv.updated_at)
      if (!map.has(g)) map.set(g, [])
      map.get(g)!.push(conv)
    }
    return GROUP_ORDER.filter((g) => map.has(g)).map((g) => ({ label: g, convs: map.get(g)! }))
  }, [conversations])

  /* ── Sidebar ──────────────────────────────────────────────────────────
     Desktop: static rail, collapsible to an icon strip.
     Mobile (<md): off-canvas drawer toggled by `sidebarOpen`. */
  return (
    <>
      {/* Desktop-only collapsed icon strip */}
      {collapsed && (
        <div className="relative z-10 hidden md:flex flex-col items-center w-12 bg-deck-rail border-r border-deck-line py-3 gap-1 shrink-0">
          <button onClick={() => setCollapsed(false)} className="icon-btn" title="Open sidebar">
            <PanelLeftOpen size={16} />
          </button>
          <button onClick={newChat} className="icon-btn" title="New session">
            <SquarePen size={16} />
          </button>
          <div className="flex-1" />
          <span className="led bg-live text-live animate-led mb-2" title="online" />
          <button onClick={() => openSettings('mcp')} className="icon-btn" title="Connectors">
            <Plug size={16} />
          </button>
          <button onClick={() => openSettings('general')} className="icon-btn" title="Settings">
            <Settings size={16} />
          </button>
        </div>
      )}

      {/* Full sidebar — static on desktop (hidden when collapsed), drawer on mobile */}
      <div className={`fixed md:static inset-y-0 left-0 z-40 md:z-10 flex flex-col w-[264px] min-w-[264px] bg-deck-rail border-r border-deck-line h-full shrink-0 transition-transform duration-200 md:translate-x-0 ${
        sidebarOpen ? 'translate-x-0 shadow-2xl' : '-translate-x-full'
      } ${collapsed ? 'md:hidden' : ''}`}>

      {/* Header — wordmark + status LED */}
      <div className="flex items-center justify-between px-3.5 pt-4 pb-3 border-b border-deck-line shrink-0">
        <div className="flex items-center gap-2">
          <span className="led bg-live text-live animate-led" />
          <span className="font-mono font-bold text-[15px] tracking-[0.14em] text-fg">AGENT</span>
          <span className="font-mono text-[9px] text-amber/60 tracking-widest mt-0.5">/deck</span>
        </div>
        <div className="flex items-center gap-0.5">
          <button onClick={newChat} className="icon-btn w-7 h-7" title="New session">
            <SquarePen size={15} />
          </button>
          <button onClick={() => setCollapsed(true)} className="icon-btn w-7 h-7 hidden md:flex" title="Collapse">
            <PanelLeftClose size={15} />
          </button>
          <button onClick={() => setSidebarOpen(false)} className="icon-btn w-7 h-7 md:hidden" title="Close">
            <X size={15} />
          </button>
        </div>
      </div>

      {/* Conversation list */}
      <div className="flex-1 overflow-y-auto px-2 py-2">
        <div className="deck-label px-2 pt-1 pb-2">// sessions [{conversations.length}]</div>

        {loadingList && conversations.length === 0 && (
          <div className="space-y-1.5 px-2 mt-1 animate-pulse">
            {Array.from({ length: 6 }).map((_, i) => (
              <div key={i} className="h-7 bg-fg/[0.05] rounded" />
            ))}
          </div>
        )}

        {!loadingList && conversations.length === 0 && (
          <p className="font-mono text-fg/40 text-[11px] text-center mt-8 px-4 leading-relaxed">
            no sessions logged.<br />
            <span className="text-amber/60">❯</span> start one above.
          </p>
        )}

        {groups.map((group) => (
          <div key={group.label} className="mb-1">
            <div className="flex items-center gap-2 px-2 pt-3 pb-1.5 select-none">
              <span className="deck-label">{group.label}</span>
              <span className="flex-1 h-px bg-deck-line" />
            </div>
            {group.convs.map((conv) => (
              <ConvItem
                key={conv.id}
                conv={conv}
                isActive={activeConvId === conv.id}
                isEditing={editingId === conv.id}
                editValue={editValue}
                onSelect={() => selectConv(conv)}
                onStartEdit={(e) => startEdit(e, conv)}
                onDelete={(e) => deleteConv(e, conv.id)}
                onEditChange={setEditValue}
                onEditSave={() => saveEdit(conv.id)}
                onEditCancel={() => setEditingId(null)}
              />
            ))}
          </div>
        ))}
      </div>

      {/* Bottom nav */}
      <div className="border-t border-deck-line p-2 space-y-0.5 shrink-0">
        <button onClick={() => openSettings('mcp')} className="sidebar-nav-btn">
          <Plug size={14} />
          <span>connectors</span>
        </button>
        <button onClick={() => openSettings('general')} className="sidebar-nav-btn">
          <Settings size={14} />
          <span>settings</span>
        </button>
      </div>
      </div>
    </>
  )
}

/* ── Conversation item ───────────────────────────────────────────────────── */

interface ConvItemProps {
  conv: Conversation
  isActive: boolean
  isEditing: boolean
  editValue: string
  onSelect: () => void
  onStartEdit: (e: React.MouseEvent) => void
  onDelete: (e: React.MouseEvent) => void
  onEditChange: (v: string) => void
  onEditSave: () => void
  onEditCancel: () => void
}

function ConvItem({
  conv, isActive, isEditing, editValue,
  onSelect, onStartEdit, onDelete, onEditChange, onEditSave, onEditCancel,
}: ConvItemProps) {
  return (
    <div
      onClick={onSelect}
      className={`group relative flex items-center gap-2 pl-2.5 pr-2 py-1.5 my-px cursor-pointer transition-all duration-150 border-l-2 ${
        isActive
          ? 'border-amber bg-amber/[0.08] text-fg'
          : 'border-transparent text-fg/60 hover:bg-fg/[0.04] hover:text-fg/90'
      }`}
    >
      {isEditing ? (
        <div className="flex flex-1 items-center gap-1 min-w-0" onClick={(e) => e.stopPropagation()}>
          <input
            autoFocus
            className="flex-1 bg-amber/[0.08] text-fg text-xs font-mono rounded px-2 py-1 outline-none min-w-0 border border-amber/30"
            value={editValue}
            onChange={(e) => onEditChange(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === 'Enter') onEditSave()
              if (e.key === 'Escape') onEditCancel()
            }}
          />
          <button onClick={onEditSave} className="icon-btn w-6 h-6 shrink-0"><Check size={11} /></button>
          <button onClick={onEditCancel} className="icon-btn w-6 h-6 shrink-0"><X size={11} /></button>
        </div>
      ) : (
        <>
          <span className={`shrink-0 font-mono text-[11px] ${isActive ? 'text-amber' : 'text-fg/35 group-hover:text-amber/60'}`}>❯</span>
          <span className="flex-1 truncate min-w-0 text-[12.5px] leading-snug">{conv.title}</span>
          <div className="hidden group-hover:flex items-center gap-0.5 shrink-0">
            <button onClick={onStartEdit} className="icon-btn w-6 h-6 text-fg/30 hover:text-amber" title="Rename">
              <Pencil size={11} />
            </button>
            <button onClick={onDelete} className="icon-btn w-6 h-6 text-fg/30 hover:text-alert" title="Delete">
              <Trash2 size={11} />
            </button>
          </div>
        </>
      )}
    </div>
  )
}
