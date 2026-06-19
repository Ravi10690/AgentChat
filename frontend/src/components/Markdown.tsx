/**
 * Markdown — renders agent/system message text as real GFM markdown
 * (lists, tables, headings, links, task lists) styled for the Command Deck
 * theme, with syntax-highlighted fenced code blocks.
 */

import ReactMarkdown from 'react-markdown'
import type { Components } from 'react-markdown'
import remarkGfm from 'remark-gfm'
import rehypeHighlight from 'rehype-highlight'
import 'highlight.js/styles/github-dark.css'

const components: Components = {
  code({ className, children, ...props }) {
    const isBlock = /hljs|language-/.test(className || '')
    if (!isBlock) {
      return (
        <code className="px-1.5 py-0.5 bg-amber/[0.1] border border-amber/15 rounded text-[13px] text-amber font-mono">
          {children}
        </code>
      )
    }
    const lang = (/language-(\w+)/.exec(className || '') || [])[1] || 'sh'
    return (
      <div className="my-3 overflow-hidden border border-deck-line bg-void/60">
        <div className="flex items-center gap-1.5 px-3 py-1.5 bg-white/[0.03] border-b border-deck-line">
          <span className="led bg-alert/70 w-2 h-2" />
          <span className="led bg-amber/70 w-2 h-2" />
          <span className="led bg-live/70 w-2 h-2" />
          <span className="ml-2 font-mono text-[10px] text-white/50 tracking-wider">{lang}</span>
        </div>
        <pre className="px-4 py-3 overflow-x-auto text-[12.5px] leading-relaxed font-mono">
          <code className={className} {...props}>{children}</code>
        </pre>
      </div>
    )
  },
  a: ({ children, ...props }) => (
    <a {...props} target="_blank" rel="noreferrer"
       className="text-cyan underline decoration-cyan/40 hover:decoration-cyan break-words">
      {children}
    </a>
  ),
  ul: ({ children }) => <ul className="list-disc pl-5 my-2 space-y-1">{children}</ul>,
  ol: ({ children }) => <ol className="list-decimal pl-5 my-2 space-y-1">{children}</ol>,
  li: ({ children }) => <li className="leading-relaxed pl-0.5">{children}</li>,
  h1: ({ children }) => <h1 className="text-lg font-semibold text-white mt-4 mb-2">{children}</h1>,
  h2: ({ children }) => <h2 className="text-base font-semibold text-white mt-4 mb-2">{children}</h2>,
  h3: ({ children }) => <h3 className="text-[15px] font-semibold text-white/95 mt-3 mb-1.5">{children}</h3>,
  p: ({ children }) => <p className="my-2 leading-[1.72]">{children}</p>,
  strong: ({ children }) => <strong className="font-semibold text-white">{children}</strong>,
  em: ({ children }) => <em className="italic text-white/85">{children}</em>,
  blockquote: ({ children }) => (
    <blockquote className="border-l-2 border-amber/40 pl-3 my-2 text-white/75">{children}</blockquote>
  ),
  hr: () => <hr className="my-3 border-deck-line" />,
  table: ({ children }) => (
    <div className="my-3 overflow-x-auto">
      <table className="w-full text-[13px] border border-deck-line border-collapse">{children}</table>
    </div>
  ),
  th: ({ children }) => (
    <th className="border border-deck-line px-2 py-1 bg-white/[0.03] text-left font-mono text-[11px] uppercase tracking-wider text-white/65">
      {children}
    </th>
  ),
  td: ({ children }) => <td className="border border-deck-line px-2 py-1 text-white/85">{children}</td>,
}

export function Markdown({ content }: { content: string }) {
  if (!content) return null
  return (
    <ReactMarkdown remarkPlugins={[remarkGfm]} rehypePlugins={[rehypeHighlight]} components={components}>
      {content}
    </ReactMarkdown>
  )
}
