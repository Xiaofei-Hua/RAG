import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import { apiUrl } from '@/utils/api'

export interface ChatMessage {
  id?: string
  role: 'user' | 'assistant' | 'system'
  content: string
  timestamp?: number
  isStreaming?: boolean
  sources?: SourceDocument[]
  intent?: string
  processingTime?: number
  metadata?: Record<string, any>
  structuredAnswer?: StructuredAnswer | null
  feedbackSubmitted?: boolean
  correctionStatus?: string
}

export interface SourceDocument {
  content: string
  source?: string
  title?: string
  score: number | null
  document_id?: string | null
  ingestion_generation?: string | null
  file_hash?: string | null
  chunk_id?: string | null
  page?: number | null
  section?: string | null
  original_available?: boolean
}

export interface ChatResponse {
  response: string
  session_id: string
  intent: string
  sources: SourceDocument[]
  processing_time_ms: number
  metadata: Record<string, any>
}

export interface StructuredAnswer {
  summary: string
  details: string[]
  steps: string[]
  notes: string
  sources: string[]
  gaps: string
}

export interface StreamEvent {
  type: 'session' | 'status' | 'intent' | 'node' | 'token' | 'done' | 'error'
  session_id?: string
  message?: string
  intent?: string
  confidence?: number
  route?: string
  force_rag?: boolean
  name?: string
  content?: string
  full_response?: string
  sources?: SourceDocument[]
  processing_time_ms?: number
  metadata?: Record<string, any>
}

export const useChatStore = defineStore('chat', () => {
  // State
  const messages = ref<ChatMessage[]>([])
  const sessionId = ref<string>('')
  const isLoading = ref(false)
  const isStreaming = ref(false)
  const error = ref<string | null>(null)
  const currentIntent = ref<string>('')
  const currentNode = ref<string>('')
  const mode = ref<'thinking' | 'fast'>('thinking')
  let activeController: AbortController | null = null

  function cancelPending() {
    activeController?.abort()
    activeController = null
    isLoading.value = false
    isStreaming.value = false
    currentIntent.value = ''
    currentNode.value = ''
    for (const message of messages.value) message.isStreaming = false
  }

  function beginRequest() {
    cancelPending()
    activeController = new AbortController()
    return activeController.signal
  }

  // Getters
  const messageCount = computed(() => messages.value.length)
  const lastMessage = computed(() => messages.value[messages.value.length - 1])

  // Actions
  async function initSession() {
    if (!sessionId.value) {
      sessionId.value = generateSessionId()
    }
  }

  function startChat(content: string) {
    const signal = beginRequest()
    messages.value.push({ role: 'user', content, timestamp: Date.now() })
    error.value = null
    return signal
  }

  function postChat(message: string, stream: boolean, signal: AbortSignal) {
    return fetch(apiUrl(stream ? 'api/chat/stream' : 'api/chat'), {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      signal,
      body: JSON.stringify({ message, session_id: sessionId.value, stream, mode: mode.value }),
    })
  }

  async function sendMessage(content: string): Promise<ChatResponse | null> {
    const text = content.trim()
    if (!text) return null
    const signal = startChat(text)

    isLoading.value = true

    try {
      const response = await postChat(text, false, signal)
      if (signal.aborted) return null

      if (!response.ok) {
        throw new Error(`HTTP error! status: ${response.status}`)
      }

      const data: ChatResponse = await response.json()
      if (signal.aborted) return null

      messages.value.push({
        role: 'assistant',
        content: data.response,
        timestamp: Date.now(),
        sources: data.sources,
        intent: data.intent,
        processingTime: data.processing_time_ms,
        metadata: data.metadata,
        structuredAnswer: data.metadata?.structured_answer || null,
      })

      sessionId.value = data.session_id

      return data
    } catch (e: any) {
      if (signal.aborted) return null
      error.value = e.message || '发送消息失败'
      console.error('Send message error:', e)

      messages.value.push({
        role: 'assistant',
        content: '抱歉，发生了错误。请稍后重试。',
        timestamp: Date.now(),
      })

      throw e
    } finally {
      if (!signal.aborted) {
        isLoading.value = false
        activeController = null
      }
    }
  }

  async function sendMessageStream(content: string): Promise<void> {
    const text = content.trim()
    if (!text) return
    const signal = startChat(text)

    const assistantId = generateSessionId()
    messages.value.push({
      id: assistantId,
      role: 'assistant',
      content: '',
      timestamp: Date.now(),
      isStreaming: true,
    })

    const assistant = computed(() => messages.value.find(message => message.id === assistantId))
    isStreaming.value = true

    let reader: ReadableStreamDefaultReader<Uint8Array> | undefined
    try {
      const response = await postChat(text, true, signal)
      if (signal.aborted) return

      if (!response.ok) {
        throw new Error(`HTTP error! status: ${response.status}`)
      }

      reader = response.body?.getReader()
      if (!reader) {
        throw new Error('No reader available')
      }

      const decoder = new TextDecoder()
      let buffer = ''

      while (true) {
        const { done, value } = await reader.read()
        if (signal.aborted) {
          await reader.cancel()
          return
        }
        if (done) break

        buffer += decoder.decode(value, { stream: true })
        const lines = buffer.split('\n')
        buffer = lines.pop() || ''

        for (const line of lines) {
          if (!line.startsWith('data: ') || signal.aborted || !assistant.value) continue
          try {
            handleStreamEvent(JSON.parse(line.slice(6)), assistant.value)
          } catch (e) {
            console.error('Failed to parse event:', line, e)
          }
        }
      }

      if (assistant.value?.isStreaming) markIncomplete(assistant.value, 'stream_ended')
    } catch (e: any) {
      if (signal.aborted) return
      error.value = e.message || '流式输出失败'
      console.error('Stream error:', e)

      if (assistant.value) markIncomplete(assistant.value, 'stream_error')
    } finally {
      reader?.releaseLock()
      if (!signal.aborted) {
        isStreaming.value = false
        currentIntent.value = ''
        currentNode.value = ''
        activeController = null
      }
    }
  }

  function handleStreamEvent(event: StreamEvent, message: ChatMessage) {
    switch (event.type) {
      case 'session':
        if (event.session_id && event.session_id !== sessionId.value) {
          sessionId.value = event.session_id
        }
        break

      case 'status':
        // Status message (e.g., "正在分析意图...")
        console.log('Status:', event.message)
        break

      case 'intent':
        currentIntent.value = event.intent || ''
        message.intent = event.intent || ''
        message.metadata = {
          ...(message.metadata || {}),
          route: event.route || '',
          force_rag: event.force_rag || false,
        }
        break

      case 'node':
        currentNode.value = event.name || ''
        break

      case 'token':
        if (event.content) {
          message.content += event.content
        }
        break

      case 'done':
        message.isStreaming = false
        if (event.full_response) {
          message.content = event.full_response
        }
        if (event.sources) {
          message.sources = event.sources
        }
        if (event.processing_time_ms !== undefined) {
          message.processingTime = event.processing_time_ms
        }
        if (event.metadata) {
          message.metadata = event.metadata
          message.structuredAnswer = event.metadata?.structured_answer || null
        }
        break

      case 'error':
        error.value = event.message || '未知错误'
        markIncomplete(message, 'stream_error')
        break
    }
  }

  function markIncomplete(message: ChatMessage, reason: string) {
    if (!message.content) message.content = reason === 'cancelled' ? '已停止生成。' : '回答未能生成，请重试。'
    message.isStreaming = false
    message.metadata = { ...message.metadata, generation_complete: false, status: 'incomplete', reason }
  }

  function stopStreaming() {
    if (!isStreaming.value) return
    const message = messages.value.find(item => item.role === 'assistant' && item.isStreaming)
    if (message) markIncomplete(message, 'cancelled')
    cancelPending()
  }

  async function loadHistory(sid: string) {
    const signal = beginRequest()
    isLoading.value = true
    error.value = null
    try {
      const response = await fetch(apiUrl(`api/chat/history/${sid}?limit=50`), {
        signal,
      })
      if (signal.aborted) return false
      if (!response.ok) {
        throw new Error(`HTTP error! status: ${response.status}`)
      }

      const data = await response.json()
      if (signal.aborted) return false
      const rawMessages: Array<{ role: string; content: string; timestamp?: number; sources?: SourceDocument[]; metadata?: ChatMessage['metadata'] }> = data.messages || []
      messages.value = rawMessages.map((m) => ({
        role: m.role as 'user' | 'assistant',
        content: m.content,
        timestamp: m.timestamp ? m.timestamp * 1000 : Date.now(),
        metadata: m.metadata,
        sources: Array.isArray(m.sources) ? m.sources : [],
      }))
      sessionId.value = sid
      return true
    } catch (e) {
      if (signal.aborted) return false
      error.value = '会话记录暂时无法加载，请稍后重试。'
      console.error('Load history error:', e)
      return false
    } finally {
      if (!signal.aborted) {
        isLoading.value = false
        activeController = null
      }
    }
  }

  function clearMessages() {
    cancelPending()
    messages.value = []
  }

  function newSession() {
    clearMessages()
    sessionId.value = generateSessionId()
    error.value = null
  }

  // 反馈沿用消息的 trace_id / message_id，使负反馈能定位到推理记录。
  async function submitFeedback(
    msg: ChatMessage,
    feedbackType: 'THUMBS_UP' | 'THUMBS_DOWN' | 'CORRECTION' | 'FLAG',
    correctedAnswer?: string,
  ): Promise<boolean> {
    const body: Record<string, string> = {
      session_id: sessionId.value,
      message_id: msg.metadata?.message_id || '',
      trace_id: msg.metadata?.trace_id || '',
      feedback_type: feedbackType,
      content: '',
      original_answer: msg.content,
      corrected_answer: correctedAnswer || '',
    }
    try {
      const resp = await fetch(apiUrl('api/feedback'), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body),
      })
      if (!resp.ok) {
        throw new Error(`HTTP error! status: ${resp.status}`)
      }
      msg.feedbackSubmitted = true
      return true
    } catch (e) {
      console.error('Feedback submit error:', e)
      return false
    }
  }

  return {
    // State
    messages,
    sessionId,
    isLoading,
    isStreaming,
    error,
    currentIntent,
    currentNode,
    mode,
    // Getters
    messageCount,
    lastMessage,
    // Actions
    initSession,
    sendMessage,
    sendMessageStream,
    stopStreaming,
    loadHistory,
    clearMessages,
    newSession,
    submitFeedback,
  }
})

function generateSessionId(): string {
  return 'session_' + Math.random().toString(36).substring(2, 15) + '_' + Date.now().toString(36)
}
