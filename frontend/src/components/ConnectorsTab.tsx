import { useEffect, useRef, useState } from 'react'
import { Plug, CheckCircle, AlertCircle, Loader2, ExternalLink, Unplug } from 'lucide-react'
import { api } from '../api/client'
import type { Connector } from '../api/types'

export function ConnectorsTab() {
  const [connectors, setConnectors] = useState<Connector[]>([])
  const [error, setError] = useState('')

  const load = async () => {
    try {
      setConnectors(await api.connectors.list())
    } catch (e: any) {
      setError(e.message ?? 'Failed to load connectors')
    }
  }

  useEffect(() => { load() }, [])

  return (
    <div className="p-5 space-y-3">
      <p className="text-white/40 text-sm leading-relaxed">
        Connect services to give the agent access to your data and tools.
      </p>
      {error && <p className="text-red-400 text-xs">{error}</p>}
      {connectors.map((c) => (
        <ConnectorCard key={c.name} connector={c} onRefresh={load} />
      ))}
      {connectors.length === 0 && !error && (
        <p className="text-white/20 text-sm text-center py-4">Loading…</p>
      )}
    </div>
  )
}

/* ── Individual connector card ───────────────────────────────────────────── */

function ConnectorCard({
  connector: initial,
  onRefresh,
}: {
  connector: Connector
  onRefresh: () => void
}) {
  const [connector, setConnector] = useState(initial)
  const [showForm, setShowForm] = useState(false)
  const [envValues, setEnvValues] = useState<Record<string, string>>({})
  const [remoteToken, setRemoteToken] = useState('')
  const [busy, setBusy] = useState(false)
  const [cardError, setCardError] = useState('')
  const pollRef = useRef<ReturnType<typeof setInterval> | null>(null)

  useEffect(() => { setConnector(initial) }, [initial])

  const stopPolling = () => {
    if (pollRef.current) { clearInterval(pollRef.current); pollRef.current = null }
  }

  const connectOAuth = async () => {
    setBusy(true); setCardError('')
    try {
      const { auth_url } = await api.connectors.authUrl(connector.name)
      window.open(auth_url, '_blank', 'width=600,height=700')
      setConnector((c) => ({ ...c, status: 'connecting' }))

      pollRef.current = setInterval(async () => {
        const list = await api.connectors.list()
        const updated = list.find((c) => c.name === connector.name)
        if (updated && updated.status === 'connected') {
          setConnector(updated)
          stopPolling()
          setBusy(false)
          onRefresh()
        }
      }, 2000)

      // Stop polling after 5 minutes
      setTimeout(() => {
        if (pollRef.current) {
          stopPolling()
          setBusy(false)
          setConnector((c) => c.status === 'connecting' ? { ...c, status: 'not_connected' } : c)
        }
      }, 300_000)
    } catch (e: any) {
      setCardError(e.message ?? 'Failed to start OAuth')
      setBusy(false)
    }
  }

  const connectNpm = async () => {
    setBusy(true); setCardError('')
    try {
      await api.mcp.add(
        connector.name,
        'npx',
        ['-y', connector.mcp_package, ...connector.default_args],
        envValues,
      )
      setShowForm(false)
      setEnvValues({})
      onRefresh()
    } catch (e: any) {
      setCardError(e.message ?? 'Failed to connect')
    } finally {
      setBusy(false)
    }
  }

  const connectRemote = async () => {
    setBusy(true); setCardError('')
    try {
      await api.connectors.connect(connector.name, remoteToken)
      setShowForm(false)
      setRemoteToken('')
      onRefresh()
    } catch (e: any) {
      setCardError(e.message ?? 'Failed to connect')
    } finally {
      setBusy(false)
    }
  }

  const disconnect = async () => {
    setBusy(true); setCardError('')
    try {
      await api.connectors.disconnect(connector.name)
      onRefresh()
    } catch (e: any) {
      setCardError(e.message ?? 'Failed to disconnect')
    } finally {
      setBusy(false)
    }
  }

  const isConnected = connector.status === 'connected'
  const isSetupRequired = connector.status === 'setup_required'
  const isConnecting = connector.status === 'connecting'
  const isReauth = connector.status === 'needs_reauth'

  return (
    <div className={`rounded-xl border bg-white/[0.03] overflow-hidden transition-colors ${
      isConnected ? 'border-emerald-500/30' : isReauth ? 'border-amber-500/40' : 'border-white/[0.08]'
    }`}>
      <div className="flex items-center gap-3 px-4 py-3">
        <span className="shrink-0">
          {isConnected && <CheckCircle size={15} className="text-emerald-400" />}
          {isConnecting && <Loader2 size={15} className="text-blue-400 animate-spin" />}
          {(connector.status === 'error' || isReauth) && <AlertCircle size={15} className="text-amber-400" />}
          {(connector.status === 'not_connected' || isSetupRequired) && (
            <Plug size={15} className="text-white/20" />
          )}
        </span>

        <div className="flex-1 min-w-0">
          <div className="flex items-center gap-2">
            <span className="text-white/85 text-sm font-medium">{connector.label}</span>
            {connector.type === 'oauth' && (
              <span className="text-[10px] text-blue-400/70 bg-blue-400/10 px-1.5 py-0.5 rounded-full">OAuth</span>
            )}
            {connector.type === 'remote' && (
              <span className="text-[10px] text-violet-400/70 bg-violet-400/10 px-1.5 py-0.5 rounded-full">Remote</span>
            )}
            {isSetupRequired && (
              <span className="text-[10px] text-amber-400/70 bg-amber-400/10 px-1.5 py-0.5 rounded-full">Setup required</span>
            )}
            {isReauth && (
              <span className="text-[10px] text-amber-400/90 bg-amber-400/15 px-1.5 py-0.5 rounded-full">Reconnect needed</span>
            )}
          </div>
          <div className="text-white/35 text-xs mt-0.5 truncate">{connector.description}</div>
          {isReauth && (
            <div className="text-amber-400/70 text-xs mt-0.5">Authorization expired or revoked — reconnect to continue.</div>
          )}
          {isConnected && connector.tool_count > 0 && (
            <div className="text-emerald-400/60 text-xs mt-0.5">{connector.tool_count} tools available</div>
          )}
        </div>

        {isConnected ? (
          <button
            onClick={disconnect}
            disabled={busy}
            className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-white/[0.06] hover:bg-red-500/20 hover:text-red-400 text-white/50 text-xs transition-colors disabled:opacity-40"
          >
            <Unplug size={12} />
            Disconnect
          </button>
        ) : (
          <button
            onClick={() => {
              if (isSetupRequired || isConnecting) return
              if (connector.type === 'oauth') connectOAuth()
              else setShowForm((v) => !v)
            }}
            disabled={busy || isSetupRequired || isConnecting}
            title={isSetupRequired ? `Add to .env: ${connector.missing_env_keys.join(', ')}` : undefined}
            className={`flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium transition-colors disabled:opacity-40 disabled:cursor-not-allowed ${
              isReauth
                ? 'bg-amber-500/20 hover:bg-amber-500/35 text-amber-300'
                : 'bg-accent/20 hover:bg-accent/40 text-accent'
            }`}
          >
            {isConnecting ? (
              <><Loader2 size={12} className="animate-spin" /> Connecting…</>
            ) : isReauth ? (
              <><ExternalLink size={12} /> Reconnect</>
            ) : connector.type === 'oauth' ? (
              <><ExternalLink size={12} /> Connect</>
            ) : (
              'Connect'
            )}
          </button>
        )}
      </div>

      {showForm && connector.type === 'npm' && !isConnected && (
        <div className="border-t border-white/[0.07] px-4 pb-4 pt-3 space-y-2">
          {connector.env_keys.map((key) => (
            <input
              key={key}
              className="input-field"
              placeholder={key}
              type="password"
              value={envValues[key] ?? ''}
              onChange={(e) => setEnvValues((v) => ({ ...v, [key]: e.target.value }))}
            />
          ))}
          {cardError && <p className="text-red-400 text-xs">{cardError}</p>}
          <div className="flex gap-2 pt-1">
            <button
              onClick={connectNpm}
              disabled={busy}
              className="flex-1 py-1.5 rounded-lg bg-accent hover:bg-accent/90 text-white text-xs font-medium transition-colors disabled:opacity-50"
            >
              {busy ? 'Connecting…' : 'Connect'}
            </button>
            <button
              onClick={() => { setShowForm(false); setCardError('') }}
              className="py-1.5 px-3 rounded-lg bg-white/[0.06] hover:bg-white/[0.1] text-white/55 text-xs transition-colors"
            >
              Cancel
            </button>
          </div>
        </div>
      )}

      {showForm && connector.type === 'remote' && !isConnected && (
        <div className="border-t border-white/[0.07] px-4 pb-4 pt-3 space-y-2">
          <p className="text-white/30 text-xs font-mono truncate">{connector.url}</p>
          <input
            className="input-field"
            placeholder="Bearer token (leave blank for public servers)"
            type="password"
            value={remoteToken}
            onChange={(e) => setRemoteToken(e.target.value)}
          />
          {cardError && <p className="text-red-400 text-xs">{cardError}</p>}
          <div className="flex gap-2 pt-1">
            <button
              onClick={connectRemote}
              disabled={busy}
              className="flex-1 py-1.5 rounded-lg bg-accent hover:bg-accent/90 text-white text-xs font-medium transition-colors disabled:opacity-50"
            >
              {busy ? 'Connecting…' : 'Connect'}
            </button>
            <button
              onClick={() => { setShowForm(false); setCardError('') }}
              className="py-1.5 px-3 rounded-lg bg-white/[0.06] hover:bg-white/[0.1] text-white/55 text-xs transition-colors"
            >
              Cancel
            </button>
          </div>
        </div>
      )}

      {cardError && !showForm && (
        <div className="border-t border-white/[0.07] px-4 py-2">
          <p className="text-red-400 text-xs">{cardError}</p>
        </div>
      )}

      {isSetupRequired && (
        <div className="border-t border-white/[0.07] px-4 py-2">
          <p className="text-amber-400/60 text-xs">
            Add to <code className="font-mono">.env</code>:{' '}
            {connector.missing_env_keys.join(', ')}
          </p>
        </div>
      )}
    </div>
  )
}
