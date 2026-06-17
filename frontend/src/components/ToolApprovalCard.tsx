/**
 * ToolApprovalCard — console authorization gate shown above the input
 * when the graph pauses (human-in-the-loop).
 *
 *   ✓ APPROVE            — run once
 *   ⇉ APPROVE ALL        — approve remaining calls this turn
 *   ⚿ REMEMBER           — grant session permission
 *   ✕ DENY               — block this call
 */

import { ShieldAlert, Check, Lock, X, ChevronsRight } from 'lucide-react'
import { useStore } from '../store/store'
import { useChat } from '../hooks/useChat'

export function ToolApprovalCard() {
  const pendingApproval = useStore((s) => s.pendingApproval)
  const { resumeAfterApproval } = useChat()

  if (!pendingApproval) return null

  const { tool_name, tool_args, conv_id } = pendingApproval

  return (
    <div className="mb-3 brackets border border-amber/35 bg-amber/[0.05] scanlines animate-rise">
      <div className="p-4">
        {/* Title bar */}
        <div className="flex items-center gap-2 mb-3 pb-2.5 border-b border-amber/15">
          <ShieldAlert size={14} className="text-amber shrink-0" />
          <span className="font-mono text-[11px] tracking-[0.2em] uppercase text-amber font-semibold">
            Authorization Required
          </span>
          <span className="led bg-amber text-amber animate-led ml-auto" />
        </div>

        {/* Tool name */}
        <div className="mb-2.5 flex items-center gap-2 font-mono text-[12px]">
          <span className="text-white/30 tracking-wider">EXEC ❯</span>
          <code className="text-amber bg-amber/10 border border-amber/20 px-2 py-0.5 rounded">{tool_name}</code>
        </div>

        {/* Args trace */}
        {Object.keys(tool_args).length > 0 && (
          <div className="mb-3.5">
            <div className="font-mono text-white/30 text-[10px] uppercase tracking-[0.2em] mb-1.5">→ arguments</div>
            <pre className="text-white/65 text-[12px] font-mono bg-void/50 border border-deck-line p-3 overflow-x-auto whitespace-pre-wrap max-h-40 leading-relaxed">
              {JSON.stringify(tool_args, null, 2)}
            </pre>
          </div>
        )}

        {/* Actions */}
        <div className="flex gap-2 flex-wrap font-mono text-[11px] tracking-wider uppercase">
          <button
            onClick={() => resumeAfterApproval(conv_id, 'approve', false, false)}
            className="flex items-center gap-1.5 px-3 py-1.5 bg-live/15 hover:bg-live/25 border border-live/30 text-live transition-colors"
          >
            <Check size={13} /> approve
          </button>
          <button
            onClick={() => resumeAfterApproval(conv_id, 'approve', false, true)}
            className="flex items-center gap-1.5 px-3 py-1.5 bg-amber/15 hover:bg-amber/25 border border-amber/30 text-amber transition-colors"
          >
            <ChevronsRight size={13} /> approve all
          </button>
          <button
            onClick={() => resumeAfterApproval(conv_id, 'approve', true, false)}
            className="flex items-center gap-1.5 px-3 py-1.5 bg-viol/15 hover:bg-viol/25 border border-viol/30 text-viol transition-colors"
          >
            <Lock size={13} /> remember
          </button>
          <button
            onClick={() => resumeAfterApproval(conv_id, 'deny', false, false)}
            className="flex items-center gap-1.5 px-3 py-1.5 bg-alert/15 hover:bg-alert/25 border border-alert/30 text-alert transition-colors"
          >
            <X size={13} /> deny
          </button>
        </div>
      </div>
    </div>
  )
}
