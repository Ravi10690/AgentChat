import { create } from 'zustand'
import type { Conversation, Message, MessagePart, MCPServer, Tool, TokenStats } from '../api/types'
import { api } from '../api/client'
import DEFAULT_PROVIDERS from '../config/models'
import type { Provider, ModelRef } from '../config/models'

export type { Provider, ModelRef }
export type SettingsTab = 'general' | 'models' | 'connectors' | 'mcp' | 'tools' | 'permissions'

// The model catalogue is persisted server-side (GET/PUT /api/models). DEFAULT_PROVIDERS
// is only the bootstrap shown until hydrateProviders() resolves from the backend.
const DEFAULT_MODEL: ModelRef = { provider: 'ollama', model: 'minimax-m3:cloud' }

export interface PendingApproval {
  tool_name: string
  tool_args: Record<string, unknown>
  tool_id: string
  conv_id: string
}

interface ChatStore {
  // ── Conversations ──────────────────────────────────────────────────────────
  conversations: Conversation[]
  activeConvId: string | null
  setConversations: (c: Conversation[]) => void
  addConversation: (c: Conversation) => void
  removeConversation: (id: string) => void
  renameConversation: (id: string, title: string) => void
  setActiveConvId: (id: string | null) => void

  // ── Messages ───────────────────────────────────────────────────────────────
  messages: Record<string, Message[]>
  setMessages: (convId: string, msgs: Message[]) => void
  appendMessage: (convId: string, msg: Message) => void
  updateLastAssistantMessage: (convId: string, updater: (m: Message) => Message) => void
  upsertToolCallInLastAssistant: (convId: string, part: MessagePart) => void
  /** Drop everything from the last user message onward (inclusive=true) or just
   *  the assistant turn that followed it (inclusive=false). Used by edit/regenerate. */
  truncateFromLastUser: (convId: string, inclusive: boolean) => void

  // ── Streaming ──────────────────────────────────────────────────────────────
  streaming: Record<string, boolean>
  setStreaming: (convId: string, v: boolean) => void

  // ── Tool approval ──────────────────────────────────────────────────────────
  pendingApproval: PendingApproval | null
  setPendingApproval: (a: PendingApproval | null) => void

  // ── MCP & Tools ───────────────────────────────────────────────────────────
  mcpServers: MCPServer[]
  setMcpServers: (s: MCPServer[]) => void
  tools: Tool[]
  setTools: (t: Tool[]) => void

  // ── Token stats ───────────────────────────────────────────────────────────
  tokenStats: Record<string, TokenStats>
  setTokenStats: (convId: string, s: TokenStats) => void

  // ── Model selection ───────────────────────────────────────────────────────
  selectedModel: ModelRef
  setSelectedModel: (m: ModelRef) => void
  /** Model used per conversation — for resume continuity when user switches models */
  convModels: Record<string, ModelRef>
  setConvModel: (convId: string, model: ModelRef) => void

  // ── Model catalogue (editable, persisted server-side) ──────────────────────
  providers: Provider[]
  setProviders: (p: Provider[]) => void
  hydrateProviders: () => Promise<void>

  // ── Settings modal ────────────────────────────────────────────────────────
  showSettings: boolean
  settingsTab: SettingsTab
  setShowSettings: (v: boolean) => void
  setSettingsTab: (t: SettingsTab) => void
  openSettings: (tab?: SettingsTab) => void

  // ── Mobile sidebar drawer ───────────────────────────────────────────────────
  sidebarOpen: boolean
  setSidebarOpen: (v: boolean) => void

  // ── Theme ─────────────────────────────────────────────────────────────────
  theme: 'dark' | 'light'
  setTheme: (t: 'dark' | 'light') => void
}

const STORED_THEME: 'dark' | 'light' =
  (typeof localStorage !== 'undefined' && localStorage.getItem('theme') === 'light') ? 'light' : 'dark'

export const useStore = create<ChatStore>((set) => ({
  // Conversations
  conversations: [],
  activeConvId: null,
  setConversations: (c) => set({ conversations: c }),
  addConversation: (c) => set((s) => ({ conversations: [c, ...s.conversations] })),
  removeConversation: (id) =>
    set((s) => ({
      conversations: s.conversations.filter((c) => c.id !== id),
      activeConvId: s.activeConvId === id ? null : s.activeConvId,
    })),
  renameConversation: (id, title) =>
    set((s) => ({
      conversations: s.conversations.map((c) => (c.id === id ? { ...c, title } : c)),
    })),
  setActiveConvId: (id) => set({ activeConvId: id, pendingApproval: null }),

  // Messages
  messages: {},
  setMessages: (convId, msgs) => set((s) => ({ messages: { ...s.messages, [convId]: msgs } })),
  appendMessage: (convId, msg) =>
    set((s) => ({
      messages: { ...s.messages, [convId]: [...(s.messages[convId] ?? []), msg] },
    })),
  updateLastAssistantMessage: (convId, updater) =>
    set((s) => {
      const msgs = [...(s.messages[convId] ?? [])]
      const idx = msgs.map((m, i) => ({ m, i })).reverse().find(({ m }) => m.role === 'assistant')?.i
      if (idx === undefined) return s
      msgs[idx] = updater(msgs[idx])
      return { messages: { ...s.messages, [convId]: msgs } }
    }),
  upsertToolCallInLastAssistant: (convId, part) =>
    set((s) => {
      const msgs = [...(s.messages[convId] ?? [])]
      const idx = msgs.map((m, i) => ({ m, i })).reverse().find(({ m }) => m.role === 'assistant')?.i
      if (idx === undefined) return s
      const msg = { ...msgs[idx] }
      const partIdx = msg.parts.findIndex(
        (p) => p.type === 'tool_call' && (p as any).call_id === (part as any).call_id
      )
      if (partIdx >= 0) {
        msg.parts = [...msg.parts]
        msg.parts[partIdx] = part
      } else {
        msg.parts = [...msg.parts, part]
      }
      msgs[idx] = msg
      return { messages: { ...s.messages, [convId]: msgs } }
    }),

  truncateFromLastUser: (convId, inclusive) =>
    set((s) => {
      const msgs = s.messages[convId] ?? []
      let lastU = -1
      for (let i = msgs.length - 1; i >= 0; i--) {
        if (msgs[i].role === 'user') { lastU = i; break }
      }
      if (lastU < 0) return s
      const end = inclusive ? lastU : lastU + 1
      return { messages: { ...s.messages, [convId]: msgs.slice(0, end) } }
    }),

  // Streaming
  streaming: {},
  setStreaming: (convId, v) => set((s) => ({ streaming: { ...s.streaming, [convId]: v } })),

  // Approval
  pendingApproval: null,
  setPendingApproval: (a) => set({ pendingApproval: a }),

  // MCP & Tools
  mcpServers: [],
  setMcpServers: (s) => set({ mcpServers: s }),
  tools: [],
  setTools: (t) => set({ tools: t }),

  // Token stats
  tokenStats: {},
  setTokenStats: (convId, s) =>
    set((st) => ({ tokenStats: { ...st.tokenStats, [convId]: s } })),

  // Model selection
  selectedModel: DEFAULT_MODEL,
  setSelectedModel: (m) => set({ selectedModel: m }),
  convModels: {},
  setConvModel: (convId, model) =>
    set((s) => ({ convModels: { ...s.convModels, [convId]: model } })),

  // Model catalogue — bootstrap with defaults, hydrate from server on load
  providers: DEFAULT_PROVIDERS,
  setProviders: (p) => {
    set({ providers: p })
    api.models.save(p).catch((e) => console.error('saveProviders:', e))
  },
  hydrateProviders: async () => {
    try {
      const { providers } = await api.models.get()
      if (Array.isArray(providers) && providers.length) set({ providers })
    } catch (e) {
      console.error('hydrateProviders:', e)
    }
  },

  // Settings
  showSettings: false,
  settingsTab: 'general',
  setShowSettings: (v) => set({ showSettings: v }),
  setSettingsTab: (t) => set({ settingsTab: t }),
  openSettings: (tab = 'general') => set({ showSettings: true, settingsTab: tab }),

  // Mobile sidebar drawer
  sidebarOpen: false,
  setSidebarOpen: (v) => set({ sidebarOpen: v }),

  // Theme
  theme: STORED_THEME,
  setTheme: (t) => {
    try { localStorage.setItem('theme', t) } catch { /* ignore */ }
    set({ theme: t })
  },
}))
