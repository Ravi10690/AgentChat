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
  { name: 'tools',       description: 'List all available tools' },
]

export function useSlashCommands(convId: string) {
  const appendMessage = useStore((s) => s.appendMessage)
  const removeConversation = useStore((s) => s.removeConversation)
  const setActiveConvId = useStore((s) => s.setActiveConvId)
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

        case 'tokens': {
          const stats = await api.conversations.tokens(convId)
          const byRole = Object.entries(stats.by_role)
            .map(([role, count]) => `${role}: ${(count as number).toLocaleString()}`)
            .join(' · ')
          sysMsg('tokens',
            `**Token usage** — ${stats.total.toLocaleString()} / ${stats.limit.toLocaleString()} (${stats.usage_pct}%)\n\n${byRole}`
          )
          break
        }

        case 'compact':
          await api.conversations.compact(convId)
          sysMsg('compact', 'Context compacted. Tokens freed up.')
          break

        case 'clear':
          await api.conversations.delete(convId)
          removeConversation(convId)
          setActiveConvId(null)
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
  }, [convId, sysMsg, appendMessage, removeConversation, setActiveConvId, sendMessage])

  return { commands: COMMANDS, dispatch }
}
