import type {
  Conversation, Message, MCPServer, Tool, TokenStats, Connector,
} from './types'
import type { ModelRef, Provider } from '../config/models'

const BASE = '/api'

async function get<T>(path: string): Promise<T> {
  const r = await fetch(`${BASE}${path}`)
  if (!r.ok) throw new Error(`GET ${path} → ${r.status}`)
  return r.json()
}

async function post<T>(path: string, body?: unknown): Promise<T> {
  const r = await fetch(`${BASE}${path}`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: body !== undefined ? JSON.stringify(body) : undefined,
  })
  if (!r.ok) throw new Error(`POST ${path} → ${r.status}`)
  return r.json()
}

async function patch<T>(path: string, body: unknown): Promise<T> {
  const r = await fetch(`${BASE}${path}`, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  })
  if (!r.ok) throw new Error(`PATCH ${path} → ${r.status}`)
  return r.json()
}

async function put<T>(path: string, body: unknown): Promise<T> {
  const r = await fetch(`${BASE}${path}`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  })
  if (!r.ok) throw new Error(`PUT ${path} → ${r.status}`)
  return r.json()
}

async function del<T>(path: string): Promise<T> {
  const r = await fetch(`${BASE}${path}`, { method: 'DELETE' })
  if (!r.ok) throw new Error(`DELETE ${path} → ${r.status}`)
  return r.json()
}

// ── Conversations ────────────────────────────────────────────────────────────

export const api = {
  conversations: {
    list: ()                  => get<Conversation[]>('/conversations'),
    create: (title = 'New Chat') => post<Conversation>('/conversations', { title }),
    rename: (id: string, title: string) => patch('/conversations/' + id + '/title', { title }),
    delete: (id: string)      => del('/conversations/' + id),
    messages: (id: string)    => get<Message[]>('/conversations/' + id + '/messages'),
    tokens: (id: string)      => get<TokenStats>('/conversations/' + id + '/tokens'),
    compact: (id: string)     => post('/conversations/' + id + '/compact'),
    permissions: (id: string) => get<{ permissions: string[] }>('/conversations/' + id + '/permissions'),
    revokePermission: (id: string, tool: string) =>
      del('/conversations/' + id + '/permissions/' + encodeURIComponent(tool)),
  },

  chat: {
    /** Returns the raw fetch Response so caller can stream SSE */
    send: (convId: string, message: string, m: ModelRef, signal?: AbortSignal): Promise<Response> =>
      fetch(`${BASE}/conversations/${convId}/message`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ message, provider: m.provider, model: m.model }),
        signal,
      }),

    resume: (convId: string, action: 'approve' | 'deny', grant_session: boolean, m: ModelRef, approve_all_batch = false, signal?: AbortSignal): Promise<Response> =>
      fetch(`${BASE}/conversations/${convId}/resume`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ action, grant_session, approve_all_batch, provider: m.provider, model: m.model }),
        signal,
      }),

    regenerate: (convId: string, m: ModelRef, signal?: AbortSignal): Promise<Response> =>
      fetch(`${BASE}/conversations/${convId}/regenerate`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ provider: m.provider, model: m.model }),
        signal,
      }),

    editLast: (convId: string, message: string, m: ModelRef, signal?: AbortSignal): Promise<Response> =>
      fetch(`${BASE}/conversations/${convId}/edit`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ message, provider: m.provider, model: m.model }),
        signal,
      }),
  },

  mcp: {
    list: ()                        => get<MCPServer[]>('/mcp/servers'),
    add: (name: string, command: string, args: string[], env: Record<string, string> = {}) =>
      post('/mcp/servers', { name, command, args, env }),
    addRemote: (name: string, url: string, token = '', transport: 'http' | 'sse' = 'http') =>
      post('/mcp/servers', { name, url, transport, headers: token ? { Authorization: `Bearer ${token}` } : {} }),
    remove: (name: string)          => del('/mcp/servers/' + name),
  },

  tools: {
    list: () => get<Tool[]>('/tools'),
  },

  models: {
    /** Persisted provider/model catalogue (single source of truth) */
    get:  ()                       => get<{ providers: Provider[] }>('/models'),
    save: (providers: Provider[])  => put<{ providers: Provider[] }>('/models', { providers }),
  },

  connectors: {
    list: ()                => get<Connector[]>('/connectors'),
    authUrl: (name: string) => get<{ auth_url: string }>(`/connectors/${name}/auth`),
    customAuthUrl: (name: string) => get<{ auth_url: string }>(`/connectors/custom/${name}/auth`),
    addCustom: (body: {
      label: string; mcp_url: string; description?: string; transport?: string;
      auth_url?: string; token_url?: string; client_id?: string;
      client_secret?: string; scopes?: string;
    }) => post<{ needs_manual?: boolean; name: string; type?: string }>('/connectors/custom', body),
    connect: (name: string, token: string) =>
      post(`/connectors/${name}/connect`, { token }),
    disconnect: (name: string) => del<{ ok: boolean }>(`/connectors/${name}`),
  },
}
