import { useEffect, useRef } from 'react'
import { useStore } from '../store/store'
import { api } from '../api/client'
import { Message } from './Message'
import { InputBar } from './InputBar'
import { ToolApprovalCard } from './ToolApprovalCard'
import { ChatHeader } from './ChatHeader'
import type { Message as IMessage } from '../api/types'

interface Props {
  convId: string
}

// Stable reference so the Zustand selector never returns a fresh array
// (returning `?? []` inline causes "getSnapshot should be cached" → render loop).
const EMPTY_MESSAGES: IMessage[] = []

export function ChatArea({ convId }: Props) {
  const messages = useStore((s) => s.messages[convId] ?? EMPTY_MESSAGES)
  const setMessages = useStore((s) => s.setMessages)
  const pendingApproval = useStore((s) => s.pendingApproval)
  const bottomRef = useRef<HTMLDivElement>(null)

  /* Load messages when conversation changes */
  useEffect(() => {
    api.conversations.messages(convId)
      .then((msgs) => setMessages(convId, msgs))
      .catch(console.error)
  }, [convId, setMessages])

  /* Auto-scroll to bottom on new content */
  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages, pendingApproval])

  return (
    <div className="flex flex-col h-full">
      {/* Header: title + action buttons */}
      <ChatHeader convId={convId} />

      {/* Message list */}
      <div className="flex-1 overflow-y-auto">
        {messages.length === 0 ? (
          <div className="flex flex-col items-center justify-center h-full gap-2">
            <span className="led bg-amber/60 text-amber animate-led" />
            <p className="font-mono text-white/25 text-[12px] tracking-wider">
              <span className="text-amber/60">❯</span> awaiting transmission…
            </p>
          </div>
        ) : (
          <div className="max-w-3xl mx-auto w-full pt-6 pb-4 px-4">
            {(() => {
              let lastUserIdx = -1
              for (let i = messages.length - 1; i >= 0; i--) {
                if (messages[i].role === 'user') { lastUserIdx = i; break }
              }
              return messages.map((msg, i) => (
                <Message
                  key={msg.id}
                  message={msg}
                  convId={convId}
                  isLast={i === messages.length - 1}
                  isLastUser={i === lastUserIdx}
                />
              ))
            })()}
            <div ref={bottomRef} />
          </div>
        )}
        {messages.length === 0 && <div ref={bottomRef} />}
      </div>

      {/* Tool approval — above the input */}
      {pendingApproval && pendingApproval.conv_id === convId && (
        <div className="max-w-3xl mx-auto w-full px-4">
          <ToolApprovalCard />
        </div>
      )}

      {/* Input bar */}
      <div className="max-w-3xl mx-auto w-full">
        <InputBar convId={convId} />
      </div>
    </div>
  )
}
