// ── Conversation & messages ──────────────────────────────────────────────────

export interface Conversation {
  id: string
  title: string
  created_at: number
  updated_at: number
}

export type MessagePartText = {
  type: 'text'
  content: string
}

export type MessagePartToolCall = {
  type: 'tool_call'
  name: string
  input: Record<string, unknown>
  output?: string
  is_error: boolean
  status: 'running' | 'done' | 'pending'
  call_id?: string
}

export type MessagePart = MessagePartText | MessagePartToolCall

export interface Message {
  id: string
  role: 'user' | 'assistant' | 'system'
  parts: MessagePart[]
  /** Only set on assistant messages that are currently streaming */
  streaming?: boolean
}

// ── SSE event payloads ───────────────────────────────────────────────────────

export interface SSEToken          { content: string }
export interface SSEToolStart      { call_id: string; name: string; input: Record<string, unknown> }
export interface SSEToolEnd        { call_id: string; name: string; output: string; is_error: boolean }
export interface SSEToolApproval   { tool_name: string; tool_args: Record<string, unknown>; tool_id: string }
export interface SSEDone           { status: 'complete' | 'awaiting_approval' }
export interface SSEError          { message: string }

// ── MCP ─────────────────────────────────────────────────────────────────────

export interface MCPServer {
  name: string
  command: string
  args: string[]
  url: string
  tool_count: number
  tool_names: string[]
}

// ── Tools ────────────────────────────────────────────────────────────────────

export interface Tool {
  name: string
  description: string
  source: 'builtin' | 'mcp'
}

// ── Token stats ──────────────────────────────────────────────────────────────

export interface TokenStats {
  total: number
  limit: number
  usage_pct: number
  by_role: Record<string, number>
  input_tokens: number
  output_tokens: number
}

// ── Connectors ───────────────────────────────────────────────────────────────

export interface Connector {
  name: string
  label: string
  description: string
  type: 'oauth' | 'npm' | 'remote' | 'custom'
  status: 'not_connected' | 'connected' | 'connecting' | 'error' | 'setup_required' | 'needs_reauth'
  tool_count: number
  missing_env_keys: string[]
  mcp_package: string
  default_args: string[]
  env_keys: string[]
  url: string
  is_custom?: boolean
  error?: string
}
