/**
 * useChat — drives SSE streaming and wires server events into the Zustand store.
 *
 * Handles:
 *  - token  → append text to the streaming assistant message
 *  - tool_start → add a "running" tool_call part
 *  - tool_end   → update that part to done/error
 *  - tool_approval → store pending approval (pauses stream)
 *  - done / error
 */

import { useCallback } from 'react'
import { api } from '../api/client'
import type { MessagePartToolCall } from '../api/types'
import { useStore } from '../store/store'
import { nanoid } from '../utils/nanoid'

// AbortControllers for in-flight streams, keyed by conversation id. Module-level
// so the Stop button can cancel regardless of which hook instance is mounted.
const _controllers = new Map<string, AbortController>()

export function useChat() {
  const {
    appendMessage, updateLastAssistantMessage, upsertToolCallInLastAssistant,
    setStreaming, setPendingApproval, truncateFromLastUser,
    selectedModel, setConvModel, convModels,
  } = useStore()

  const _drainSSE = useCallback(async (convId: string, response: Response) => {
    if (!response.ok || !response.body) {
      setStreaming(convId, false)
      return
    }

    const reader = response.body.getReader()
    const decoder = new TextDecoder()
    let buf = ''

    // Create the assistant message lazily — only when content actually arrives.
    // This avoids empty bubbles when a resume immediately hits another interrupt.
    let msgCreated = false
    const msgId = nanoid()
    const ensureMsg = () => {
      if (!msgCreated) {
        msgCreated = true
        appendMessage(convId, { id: msgId, role: 'assistant', parts: [], streaming: true })
      }
    }

    const parseEvents = (chunk: string) => {
      buf += chunk
      const events: { event: string; data: string }[] = []
      const parts = buf.split('\n\n')
      buf = parts.pop() ?? ''
      for (const block of parts) {
        const lines = block.split('\n')
        let event = 'message'
        let data = ''
        for (const line of lines) {
          if (line.startsWith('event: ')) event = line.slice(7).trim()
          else if (line.startsWith('data: ')) data = line.slice(6).trim()
        }
        if (data) events.push({ event, data })
      }
      return events
    }

    try {
      while (true) {
        const { done, value } = await reader.read()
        if (done) break
        const text = decoder.decode(value, { stream: true })
        const events = parseEvents(text)

        for (const { event, data } of events) {
          let payload: any
          try { payload = JSON.parse(data) } catch { continue }

          if (event === 'token') {
            ensureMsg()
            updateLastAssistantMessage(convId, (m) => {
              const parts = [...m.parts]
              const lastPart = parts[parts.length - 1]
              if (lastPart?.type === 'text') {
                parts[parts.length - 1] = { type: 'text', content: lastPart.content + payload.content }
              } else {
                parts.push({ type: 'text', content: payload.content })
              }
              return { ...m, parts }
            })
          }

          else if (event === 'tool_start') {
            ensureMsg()
            const part: MessagePartToolCall = {
              type: 'tool_call',
              call_id: payload.call_id,
              name: payload.name,
              input: payload.input ?? {},
              status: 'running',
              is_error: false,
            }
            upsertToolCallInLastAssistant(convId, part)
          }

          else if (event === 'tool_end') {
            ensureMsg()
            const part: MessagePartToolCall = {
              type: 'tool_call',
              call_id: payload.call_id,
              name: payload.name,
              input: {},  // already set on start
              output: payload.output,
              status: 'done',
              is_error: payload.is_error ?? false,
            }
            upsertToolCallInLastAssistant(convId, part)
          }

          else if (event === 'tool_approval') {
            setPendingApproval({
              tool_name: payload.tool_name,
              tool_args: payload.tool_args ?? {},
              tool_id: payload.tool_id ?? '',
              conv_id: convId,
            })
          }

          else if (event === 'done') {
            if (msgCreated) updateLastAssistantMessage(convId, (m) => ({ ...m, streaming: false }))
            setStreaming(convId, false)
          }

          else if (event === 'error') {
            ensureMsg()
            updateLastAssistantMessage(convId, (m) => ({
              ...m,
              streaming: false,
              parts: [...m.parts, { type: 'text', content: `\n\n⚠️ Error: ${payload.message}` }],
            }))
            setStreaming(convId, false)
          }
        }
      }
    } finally {
      if (msgCreated) updateLastAssistantMessage(convId, (m) => ({ ...m, streaming: false }))
      setStreaming(convId, false)
    }
  }, [appendMessage, updateLastAssistantMessage, upsertToolCallInLastAssistant, setStreaming, setPendingApproval])


  // Run an SSE-producing request under a fresh AbortController so it can be
  // stopped. Swallows AbortError (user-initiated stop is not an error).
  const _runStream = useCallback(async (
    convId: string,
    start: (signal: AbortSignal) => Promise<Response>,
  ) => {
    const controller = new AbortController()
    _controllers.set(convId, controller)
    setStreaming(convId, true)
    try {
      const response = await start(controller.signal)
      await _drainSSE(convId, response)
    } catch (err) {
      setStreaming(convId, false)
      if ((err as Error)?.name !== 'AbortError') console.error('stream error:', err)
    } finally {
      _controllers.delete(convId)
    }
  }, [setStreaming, _drainSSE])

  const stopStreaming = useCallback((convId: string) => {
    _controllers.get(convId)?.abort()
    _controllers.delete(convId)
    setStreaming(convId, false)
  }, [setStreaming])

  const sendMessage = useCallback(async (convId: string, text: string) => {
    if (!text.trim()) return
    // Record which model this conversation is using (for resume continuity)
    setConvModel(convId, selectedModel)
    appendMessage(convId, {
      id: nanoid(),
      role: 'user',
      parts: [{ type: 'text', content: text }],
    })
    await _runStream(convId, (signal) => api.chat.send(convId, text, selectedModel, signal))
  }, [appendMessage, _runStream, selectedModel, setConvModel])

  const resumeAfterApproval = useCallback(async (
    convId: string,
    action: 'approve' | 'deny',
    grant_session: boolean,
    approve_all_batch: boolean = false,
  ) => {
    // Use the model that was active when the message was originally sent
    const model = convModels[convId] ?? selectedModel
    setPendingApproval(null)
    await _runStream(convId, (signal) =>
      api.chat.resume(convId, action, grant_session, model, approve_all_batch, signal))
  }, [setPendingApproval, _runStream, convModels, selectedModel])

  const regenerate = useCallback(async (convId: string) => {
    const model = convModels[convId] ?? selectedModel
    truncateFromLastUser(convId, false)  // keep user msg, drop assistant turn
    await _runStream(convId, (signal) => api.chat.regenerate(convId, model, signal))
  }, [_runStream, truncateFromLastUser, convModels, selectedModel])

  const editLastMessage = useCallback(async (convId: string, text: string) => {
    if (!text.trim()) return
    setConvModel(convId, selectedModel)
    truncateFromLastUser(convId, true)   // drop old user msg + its responses
    appendMessage(convId, {
      id: nanoid(),
      role: 'user',
      parts: [{ type: 'text', content: text }],
    })
    await _runStream(convId, (signal) => api.chat.editLast(convId, text, selectedModel, signal))
  }, [appendMessage, _runStream, truncateFromLastUser, selectedModel, setConvModel])

  return { sendMessage, resumeAfterApproval, stopStreaming, regenerate, editLastMessage }
}
