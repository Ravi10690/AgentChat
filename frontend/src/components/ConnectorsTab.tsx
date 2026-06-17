import { useEffect, useState } from 'react'
import { api } from '../api/client'
import type { Connector } from '../api/types'
import { ConnectorCard } from './ConnectorCard'
import { AddCustomConnector } from './AddCustomConnector'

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
      <AddCustomConnector onAdded={load} />
      {connectors.map((c) => (
        <ConnectorCard key={c.name} connector={c} onRefresh={load} />
      ))}
      {connectors.length === 0 && !error && (
        <p className="text-white/20 text-sm text-center py-4">Loading…</p>
      )}
    </div>
  )
}
