import { useState } from 'react'
import { Plus, Trash2, Pencil, Check, X, ChevronDown, ChevronRight, AlertTriangle } from 'lucide-react'
import { useStore } from '../store/store'
import type { Provider } from '../store/store'

/* Provider ids the backend's create_llm() understands. A provider's `id` MUST
   be one of these exactly, or chat requests fail with "Unknown provider". */
const BACKEND_PROVIDERS = ['openai', 'anthropic', 'ollama', 'openrouter', 'nvidia']

const slugify = (s: string) => s.trim().toLowerCase().replace(/\s+/g, '-')

/* ── Helpers ─────────────────────────────────────────────────────────────── */

function cloneProviders(providers: Provider[]): Provider[] {
  return providers.map((p) => ({ ...p, models: [...p.models] }))
}

/* ── ModelsTab ───────────────────────────────────────────────────────────── */

export function ModelsTab() {
  const { providers, setProviders } = useStore()
  const [expanded, setExpanded] = useState<Record<string, boolean>>({})
  const [editingProvider, setEditingProvider] = useState<string | null>(null)
  const [editingModel, setEditingModel] = useState<string | null>(null)  // "provId::modelId"
  const [addingModelFor, setAddingModelFor] = useState<string | null>(null)
  const [showAddProvider, setShowAddProvider] = useState(false)

  // Editing buffers
  const [buf, setBuf] = useState({ label: '', color: '', provId: '', modelLabel: '', modelId: '' })

  const toggleExpand = (id: string) =>
    setExpanded((e) => ({ ...e, [id]: !e[id] }))

  /* ── Provider CRUD ── */

  const startEditProvider = (p: Provider) => {
    setEditingProvider(p.id)
    setBuf((b) => ({ ...b, label: p.label, color: p.color, provId: p.id }))
  }

  const saveProvider = (provId: string) => {
    const next = cloneProviders(providers)
    const p = next.find((x) => x.id === provId)
    const newId = slugify(buf.provId) || p?.id || provId
    if (p) {
      p.label = buf.label.trim() || p.label
      p.color = buf.color || p.color
      if (newId && !next.some((x) => x !== p && x.id === newId)) p.id = newId
    }
    setProviders(next)
    setEditingProvider(null)
  }

  const deleteProvider = (provId: string) =>
    setProviders(providers.filter((p) => p.id !== provId))

  const addProvider = () => {
    if (!buf.label.trim()) return
    // id must match a backend provider key — derive from the explicit id field,
    // else slugify the label. NO random suffix (that breaks the backend match).
    const id = slugify(buf.provId) || slugify(buf.label)
    if (!id || providers.some((p) => p.id === id)) return
    setProviders([...providers, { id, label: buf.label.trim(), color: buf.color || '#888', models: [] }])
    setBuf((b) => ({ ...b, label: '', color: '', provId: '' }))
    setShowAddProvider(false)
  }

  /* ── Model CRUD ── */

  const startEditModel = (provId: string, modelId: string, label: string, id: string) => {
    setEditingModel(`${provId}::${modelId}`)
    setBuf((b) => ({ ...b, modelLabel: label, modelId: id }))
  }

  const saveModel = (provId: string, modelId: string) => {
    const next = cloneProviders(providers)
    const p = next.find((x) => x.id === provId)
    if (p) {
      const m = p.models.find((m) => m.id === modelId)
      if (m) { m.label = buf.modelLabel.trim() || m.label; m.id = buf.modelId.trim() || m.id }
    }
    setProviders(next)
    setEditingModel(null)
  }

  const deleteModel = (provId: string, modelId: string) => {
    const next = cloneProviders(providers)
    const p = next.find((x) => x.id === provId)
    if (p) p.models = p.models.filter((m) => m.id !== modelId)
    setProviders(next)
  }

  const addModel = (provId: string) => {
    if (!buf.modelLabel.trim() || !buf.modelId.trim()) return
    const next = cloneProviders(providers)
    const p = next.find((x) => x.id === provId)
    if (p) p.models.push({ id: buf.modelId.trim(), label: buf.modelLabel.trim() })
    setProviders(next)
    setBuf((b) => ({ ...b, modelLabel: '', modelId: '' }))
    setAddingModelFor(null)
  }

  const inputCls = 'bg-white/[0.06] border border-white/[0.1] rounded-lg px-2.5 py-1.5 text-white text-xs outline-none focus:border-white/25 transition-colors'

  return (
    <div className="p-5 space-y-3">
      <p className="text-white/40 text-sm leading-relaxed">
        Manage providers and models available in the model selector.
      </p>
      <p className="text-white/30 text-[11px] font-mono leading-relaxed">
        Provider <span className="text-amber">id</span> must match the backend:{' '}
        <span className="text-white/55">{BACKEND_PROVIDERS.join(' · ')}</span>
      </p>

      {providers.map((prov) => (
        <div key={prov.id} className="rounded-xl border border-white/[0.08] bg-white/[0.03] overflow-hidden">
          {/* Provider header */}
          <div className="flex items-center gap-2 px-3 py-2.5">
            <button onClick={() => toggleExpand(prov.id)} className="text-white/30 hover:text-white/60 transition-colors shrink-0">
              {expanded[prov.id] ? <ChevronDown size={13} /> : <ChevronRight size={13} />}
            </button>
            <span className="w-2 h-2 rounded-full shrink-0" style={{ background: prov.color }} />

            {editingProvider === prov.id ? (
              <div className="flex items-center gap-1.5 flex-1 min-w-0">
                <input className={`${inputCls} flex-1 min-w-0`} value={buf.label} onChange={(e) => setBuf((b) => ({ ...b, label: e.target.value }))} placeholder="Provider name" />
                <input className={`${inputCls} w-28 font-mono`} value={buf.provId} onChange={(e) => setBuf((b) => ({ ...b, provId: e.target.value }))} placeholder="id (e.g. ollama)" title="Backend provider id" />
                <input type="color" value={buf.color} onChange={(e) => setBuf((b) => ({ ...b, color: e.target.value }))} className="w-6 h-6 rounded cursor-pointer bg-transparent border-0 shrink-0" title="Color" />
                <button onClick={() => saveProvider(prov.id)} className="text-emerald-400 hover:text-emerald-300 shrink-0"><Check size={13} /></button>
                <button onClick={() => setEditingProvider(null)} className="text-white/30 hover:text-white/60 shrink-0"><X size={13} /></button>
              </div>
            ) : (
              <>
                <span className="text-white/80 text-sm font-medium truncate">{prov.label}</span>
                <span className="text-white/25 text-[10px] font-mono truncate">{prov.id}</span>
                {!BACKEND_PROVIDERS.includes(prov.id) && (
                  <span
                    className="shrink-0 text-amber"
                    title={`Unknown provider id "${prov.id}" — chats will fail. Use one of: ${BACKEND_PROVIDERS.join(', ')}`}
                  >
                    <AlertTriangle size={12} />
                  </span>
                )}
                <span className="flex-1" />
                <span className="text-white/25 text-xs shrink-0">{prov.models.length} models</span>
                <button onClick={() => startEditProvider(prov)} className="icon-btn w-7 h-7 text-white/25 hover:text-white/70 shrink-0"><Pencil size={12} /></button>
                <button onClick={() => deleteProvider(prov.id)} className="icon-btn w-7 h-7 text-white/25 hover:text-red-400 shrink-0"><Trash2 size={12} /></button>
              </>
            )}
          </div>

          {/* Model list */}
          {expanded[prov.id] && (
            <div className="border-t border-white/[0.07] divide-y divide-white/[0.05]">
              {prov.models.map((model) => (
                <div key={model.id} className="flex items-center gap-2 px-4 py-2">
                  {editingModel === `${prov.id}::${model.id}` ? (
                    <div className="flex items-center gap-1.5 flex-1 min-w-0">
                      <input className={`${inputCls} w-28`} value={buf.modelLabel} onChange={(e) => setBuf((b) => ({ ...b, modelLabel: e.target.value }))} placeholder="Label" />
                      <input className={`${inputCls} flex-1 min-w-0`} value={buf.modelId} onChange={(e) => setBuf((b) => ({ ...b, modelId: e.target.value }))} placeholder="Model name" />
                      <button onClick={() => saveModel(prov.id, model.id)} className="text-emerald-400 hover:text-emerald-300 shrink-0"><Check size={13} /></button>
                      <button onClick={() => setEditingModel(null)} className="text-white/30 hover:text-white/60 shrink-0"><X size={13} /></button>
                    </div>
                  ) : (
                    <>
                      <div className="flex-1 min-w-0">
                        <span className="text-white/70 text-xs block truncate">{model.label}</span>
                        <span className="text-white/25 text-[10px] font-mono block truncate">{model.id}</span>
                      </div>
                      <button onClick={() => startEditModel(prov.id, model.id, model.label, model.id)} className="icon-btn w-6 h-6 text-white/20 hover:text-white/60"><Pencil size={11} /></button>
                      <button onClick={() => deleteModel(prov.id, model.id)} className="icon-btn w-6 h-6 text-white/20 hover:text-red-400"><Trash2 size={11} /></button>
                    </>
                  )}
                </div>
              ))}

              {/* Add model row */}
              {addingModelFor === prov.id ? (
                <div className="flex items-center gap-1.5 px-4 py-2.5">
                  <input className={`${inputCls} w-28`} value={buf.modelLabel} onChange={(e) => setBuf((b) => ({ ...b, modelLabel: e.target.value }))} placeholder="Label" />
                  <input className={`${inputCls} flex-1 min-w-0`} value={buf.modelId} onChange={(e) => setBuf((b) => ({ ...b, modelId: e.target.value }))} placeholder="Model name (e.g. llama3.2)" />
                  <button onClick={() => addModel(prov.id)} className="text-emerald-400 hover:text-emerald-300 shrink-0"><Check size={13} /></button>
                  <button onClick={() => setAddingModelFor(null)} className="text-white/30 hover:text-white/60 shrink-0"><X size={13} /></button>
                </div>
              ) : (
                <button onClick={() => { setAddingModelFor(prov.id); setBuf((b) => ({ ...b, modelLabel: '', modelId: '' })) }}
                  className="w-full flex items-center gap-2 px-4 py-2 text-white/25 hover:text-white/55 text-xs transition-colors">
                  <Plus size={12} /> Add model
                </button>
              )}
            </div>
          )}
        </div>
      ))}

      {/* Add provider */}
      {!showAddProvider ? (
        <button onClick={() => { setShowAddProvider(true); setBuf((b) => ({ ...b, label: '', color: '#888', provId: '' })) }}
          className="w-full flex items-center justify-center gap-2 py-2.5 rounded-xl border border-dashed border-white/[0.12] text-white/35 hover:text-white/65 hover:border-white/25 text-sm transition-colors">
          <Plus size={14} /> Add Provider
        </button>
      ) : (
        <div className="flex items-center gap-2 p-3 rounded-xl border border-white/[0.1] bg-white/[0.03]">
          <input className={`${inputCls} flex-1 min-w-0`} value={buf.label} onChange={(e) => setBuf((b) => ({ ...b, label: e.target.value }))} placeholder="Provider name (e.g. Ollama)" autoFocus />
          <input className={`${inputCls} w-28 font-mono`} value={buf.provId} onChange={(e) => setBuf((b) => ({ ...b, provId: e.target.value }))} placeholder="id (e.g. ollama)" title="Backend provider id — leave blank to derive from name" />
          <input type="color" value={buf.color} onChange={(e) => setBuf((b) => ({ ...b, color: e.target.value }))} className="w-7 h-7 rounded cursor-pointer bg-transparent border-0 shrink-0" title="Color" />
          <button onClick={addProvider} className="text-emerald-400 hover:text-emerald-300 shrink-0"><Check size={14} /></button>
          <button onClick={() => setShowAddProvider(false)} className="text-white/30 hover:text-white/60 shrink-0"><X size={14} /></button>
        </div>
      )}
    </div>
  )
}
