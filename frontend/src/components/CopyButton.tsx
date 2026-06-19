/** CopyButton — copies text to the clipboard and flashes a check for 1.5s. */

import { useState, useRef } from 'react'
import { Copy, Check } from 'lucide-react'

interface Props {
  /** Text to copy, or a getter resolved at click time (e.g. read from a ref). */
  text: string | (() => string)
  label?: string
  className?: string
}

export function CopyButton({ text, label, className = '' }: Props) {
  const [copied, setCopied] = useState(false)
  const timer = useRef<number | undefined>(undefined)

  const onCopy = async () => {
    const value = typeof text === 'function' ? text() : text
    if (!value) return
    try {
      await navigator.clipboard.writeText(value)
      setCopied(true)
      window.clearTimeout(timer.current)
      timer.current = window.setTimeout(() => setCopied(false), 1500)
    } catch { /* clipboard unavailable */ }
  }

  return (
    <button
      onClick={onCopy}
      title={copied ? 'Copied' : 'Copy'}
      className={`flex items-center gap-1 font-mono text-[10px] uppercase tracking-wider transition-colors ${
        copied ? 'text-live' : 'text-fg/45 hover:text-amber'
      } ${className}`}
    >
      {copied ? <Check size={11} /> : <Copy size={11} />}
      {label && <span>{copied ? 'copied' : label}</span>}
    </button>
  )
}
