import { useCallback } from 'react'
import { api } from '../api/client'
import { useStore } from '../store/store'
import { useChat } from './useChat'
import { nanoid } from '../utils/nanoid'

export interface SlashCommand {
  name: string
  description: string
}

export const COMMANDS: SlashCommand[] = [
  { name: 'compact',     description: 'Compress conversation context' },
  { name: 'clear',       description: 'Delete conversation and start fresh' },
  { name: 'help',        description: 'Show all available commands' },
  { name: 'permissions', description: 'Show session tool permissions' },
  { name: 'revoke',      description: 'Revoke a tool permission' },
  { name: 'tokens',      description: 'Show token usage stats' },
  { name: 'context',     description: 'Show context window usage with visual bar' },
  { name: 'tools',       description: 'List all available tools' },
]

function buildTokenDisplay(stats: {
  total: number
  limit: number
  usage_pct: number
  by_role: Record<string, number>
  input_tokens: number
  output_tokens: number
}): string {
  const BAR_WIDTH = 20
  const filled = Math.round((stats.usage_pct / 100) * BAR_WIDTH)
  const bar = '█'.repeat(filled) + '░'.repeat(BAR_WIDTH - filled)

  const status =
    stats.usage_pct >= 90 ? '🔴 Critical' :
    stats.usage_pct >= 70 ? '🟡 Warning'  :
                             '🟢 OK'

  const byRole = Object.entries(stats.by_role)
    .map(([role, count]) => `${role}: ${(count as number).toLocaleString()}`)
    .join(' · ')

  const llmLine = (stats.input_tokens + stats.output_tokens) > 0
    ? `\n\n**LLM reported** — input: ${stats.input_tokens.toLocaleString()} · output: ${stats.output_tokens.toLocaleString()} · total: ${(stats.input_tokens + stats.output_tokens).toLocaleString()}`
    : ''

  return (
    `**Context window** — ${status}\n\n` +
    `\`[${bar}]\` ${stats.usage_pct}%\n\n` +
    `**Used:** ${stats.total.toLocaleString()} / ${stats.limit.toLocaleString()} tokens\n\n` +
    `**By role:** ${byRole}` +
    llmLine
  )
}

export function useSlashCommands(convId: string) {
  const appendMessage = useStore((s) => s.appendMessage)
  const removeConversation = useStore((s) => s.removeConversation)
  const { sendMessage } = useChat()

  const sysMsg = useCallback((cmd: string, content: string) => {
    appendMessage(convId, {
      id: nanoid(),
      role: 'system',
      parts: [{ type: 'text', content: `/${cmd}\n\n${content}` }],
    })
  }, [convId, appendMessage])

  const dispatch = useCallback(async (name: string) => {
    try {
      switch (name) {
        case 'help':
          sysMsg('help',
            '**Commands**\n\n' +
            COMMANDS.map(c => `\`/${c.name}\` — ${c.description}`).join('\n')
          )
          break

        case 'tools': {
          const tools = await api.tools.list()
          const lines = tools.map(t => `\`${t.name}\` — ${t.description}`).join('\n')
          sysMsg('tools', `**${tools.length} tools available**\n\n${lines}`)
          break
        }

        case 'tokens':
        case 'context': {
          const stats = await api.conversations.tokens(convId)
          sysMsg(name, buildTokenDisplay(stats))
          break
        }

        case 'compact':
          await api.conversations.compact(convId)
          sysMsg('compact', 'Context compacted. Tokens freed up.')
          break

        case 'clear':
          await api.conversations.delete(convId)
          removeConversation(convId)
          break

        case 'permissions': {
          const { permissions } = await api.conversations.permissions(convId)
          if (permissions.length === 0) {
            sysMsg('permissions', '**Session permissions** — no tools auto-approved')
          } else {
            sysMsg('permissions',
              `**Session permissions** — ${permissions.length} tool${permissions.length > 1 ? 's' : ''} auto-approved\n\n` +
              permissions.map(p => `\`${p}\``).join(', ')
            )
          }
          break
        }

        case 'revoke':
          await sendMessage(convId, '/revoke')
          break
      }
    } catch (err) {
      appendMessage(convId, {
        id: nanoid(),
        role: 'system',
        parts: [{ type: 'text', content: `/error\n\n**Error running \`/${name}\`:** ${err instanceof Error ? err.message : String(err)}` }],
      })
    }
  }, [convId, sysMsg, appendMessage, removeConversation, sendMessage])

  return { commands: COMMANDS, dispatch }
}
