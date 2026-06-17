import { useState } from 'react'
import { Plus, X } from 'lucide-react'
import { api } from '../api/client'

export function AddCustomConnector({ onAdded }: { onAdded: () => void }) {
  const [open, setOpen] = useState(false)
  const [label, setLabel] = useState('')
  const [mcpUrl, setMcpUrl] = useState('')
  const [showManual, setShowManual] = useState(false)
  const [manual, setManual] = useState({
    auth_url: '', token_url: '', client_id: '', client_secret: '', scopes: '',
  })
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  const reset = () => {
    setLabel(''); setMcpUrl(''); setShowManual(false)
    setManual({ auth_url: '', token_url: '', client_id: '', client_secret: '', scopes: '' })
    setError(''); setOpen(false)
  }

  const submit = async () => {
    setBusy(true); setError('')
    try {
      const body = { label, mcp_url: mcpUrl, ...(showManual ? manual : {}) }
      const res = await api.connectors.addCustom(body)
      if (res.needs_manual) {
        setShowManual(true)
        setError('This server does not advertise OAuth. Enter the OAuth details manually.')
        return
      }
      reset()
      onAdded()
    } catch (e: any) {
      setError(e.message ?? 'Failed to add connector')
    } finally {
      setBusy(false)
    }
  }

  if (!open) {
    return (
      <button
        onClick={() => setOpen(true)}
        className="flex items-center gap-1.5 w-full justify-center py-2 rounded-xl border border-dashed border-white/[0.12] hover:border-white/25 text-white/50 hover:text-white/80 text-xs font-medium transition-colors"
      >
        <Plus size={13} /> Add custom connector
      </button>
    )
  }

  return (
    <div className="rounded-xl border border-white/[0.1] bg-white/[0.03] p-4 space-y-2">
      <div className="flex items-center justify-between">
        <span className="text-white/85 text-sm font-medium">Add custom MCP connector</span>
        <button onClick={reset} className="text-white/40 hover:text-white/70"><X size={14} /></button>
      </div>
      <input className="input-field" placeholder="Name (e.g. Linear)"
        value={label} onChange={(e) => setLabel(e.target.value)} />
      <input className="input-field" placeholder="MCP server URL (https://…)"
        value={mcpUrl} onChange={(e) => setMcpUrl(e.target.value)} />

      {showManual && (
        <div className="space-y-2 border-t border-white/[0.07] pt-2">
          <p className="text-white/40 text-xs">Manual OAuth configuration</p>
          <input className="input-field" placeholder="Authorization URL"
            value={manual.auth_url} onChange={(e) => setManual({ ...manual, auth_url: e.target.value })} />
          <input className="input-field" placeholder="Token URL"
            value={manual.token_url} onChange={(e) => setManual({ ...manual, token_url: e.target.value })} />
          <input className="input-field" placeholder="Client ID"
            value={manual.client_id} onChange={(e) => setManual({ ...manual, client_id: e.target.value })} />
          <input className="input-field" placeholder="Client Secret (optional)" type="password"
            value={manual.client_secret} onChange={(e) => setManual({ ...manual, client_secret: e.target.value })} />
          <input className="input-field" placeholder="Scopes (space separated)"
            value={manual.scopes} onChange={(e) => setManual({ ...manual, scopes: e.target.value })} />
        </div>
      )}

      {error && <p className="text-amber-400/80 text-xs">{error}</p>}
      <div className="flex gap-2 pt-1">
        <button onClick={submit} disabled={busy || !label || !mcpUrl}
          className="flex-1 py-1.5 rounded-lg bg-accent hover:bg-accent/90 text-white text-xs font-medium transition-colors disabled:opacity-50">
          {busy ? 'Adding…' : showManual ? 'Save & continue' : 'Add'}
        </button>
        <button onClick={reset}
          className="py-1.5 px-3 rounded-lg bg-white/[0.06] hover:bg-white/[0.1] text-white/55 text-xs transition-colors">
          Cancel
        </button>
      </div>
    </div>
  )
}
