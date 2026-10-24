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
  let requestGeneration = 0
  let activeController: AbortController | null = null

  function cancelPending() {
    requestGeneration += 1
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
    const controller = new AbortController()
    activeController = controller
    return { generation: requestGeneration, controller }
  }

  function isCurrent(generation: number) {
    return generation === requestGeneration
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

  async function sendMessage(content: string): Promise<ChatResponse | null> {
    if (!content.trim()) return null
    const request = beginRequest()

    // Add user message
    const userMessage: ChatMessage = {
      role: 'user',
      content: content.trim(),
      timestamp: Date.now(),
    }
    messages.value.push(userMessage)

    isLoading.value = true
    error.value = null

    try {
      const response = await fetch(apiUrl('api/chat'), {
        signal: request.controller.signal,
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          message: content.trim(),
          session_id: sessionId.value,
          stream: false,
          mode: mode.value,
        }),
      })
      if (!isCurrent(request.generation)) return null

      if (!response.ok) {
        throw new Error(`HTTP error! status: ${response.status}`)
      }

      const data: ChatResponse = await response.json()
      if (!isCurrent(request.generation)) return null

      // Add assistant message
      const assistantMessage: ChatMessage = {
        role: 'assistant',
        content: data.response,
        timestamp: Date.now(),
        sources: data.sources,
        intent: data.intent,
        processingTime: data.processing_time_ms,
        metadata: data.metadata,
        structuredAnswer: data.metadata?.structured_answer || null,
      }
      messages.value.push(assistantMessage)

      // Update session ID if new
      if (data.session_id !== sessionId.value) {
        sessionId.value = data.session_id
      }

      return data
    } catch (e: any) {
      if (!isCurrent(request.generation)) return null
      error.value = e.message || '发送消息失败'
      console.error('Send message error:', e)

      // Add error message
      messages.value.push({
        role: 'assistant',
        content: '抱歉，发生了错误。请稍后重试。',
        timestamp: Date.now(),
      })

      throw e
    } finally {
      if (isCurrent(request.generation)) {
        isLoading.value = false
        activeController = null
      }
    }
  }

  async function sendMessageStream(content: string): Promise<void> {
    if (!content.trim()) return
    const request = beginRequest()

    // Add user message
    const userMessage: ChatMessage = {
      role: 'user',
      content: content.trim(),
      timestamp: Date.now(),
    }
    messages.value.push(userMessage)

    // Add placeholder for assistant message
    const assistantId = generateSessionId()
    messages.value.push({
      id: assistantId,
      role: 'assistant',
      content: '',
      timestamp: Date.now(),
      isStreaming: true,
    })

    isStreaming.value = true
    error.value = null
    currentIntent.value = ''
    currentNode.value = ''

    let reader: ReadableStreamDefaultReader<Uint8Array> | undefined
    try {
      const response = await fetch(apiUrl('api/chat/stream'), {
        signal: request.controller.signal,
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          message: content.trim(),
          session_id: sessionId.value,
          stream: true,
          mode: mode.value,
        }),
      })
      if (!isCurrent(request.generation)) return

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
        if (!isCurrent(request.generation)) {
          await reader.cancel()
          return
        }
        if (done) break

        buffer += decoder.decode(value, { stream: true })
        const lines = buffer.split('\n')
        buffer = lines.pop() || ''

        for (const line of lines) {
          if (line.startsWith('data: ')) {
            try {
              const event: StreamEvent = JSON.parse(line.slice(6))
              handleStreamEvent(event, assistantId, request.generation)
            } catch (e) {
              console.error('Failed to parse event:', line, e)
            }
          }
        }
      }

      // Mark streaming as complete
      const assistant = messages.value.find(message => message.id === assistantId)
      if (assistant) assistant.isStreaming = false
    } catch (e: any) {
      if (!isCurrent(request.generation)) return
      error.value = e.message || '流式输出失败'
      console.error('Stream error:', e)

      // Update assistant message with error
      const assistant = messages.value.find(message => message.id === assistantId)
      if (assistant) {
        assistant.content = '抱歉，发生了错误。请稍后重试。'
        assistant.isStreaming = false
      }
    } finally {
      reader?.releaseLock()
      if (isCurrent(request.generation)) {
        isStreaming.value = false
        currentIntent.value = ''
        currentNode.value = ''
        activeController = null
      }
    }
  }

  function handleStreamEvent(event: StreamEvent, assistantId: string, generation: number) {
    if (!isCurrent(generation)) return
    const message = messages.value.find(item => item.id === assistantId)
    if (!message) return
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
        if (message) {
          message.intent = event.intent || ''
          message.metadata = {
            ...(message.metadata || {}),
            route: event.route || '',
            force_rag: event.force_rag || false,
          }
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
        if (message) {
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
        }
        break

      case 'error':
        error.value = event.message || '未知错误'
        if (message) {
          message.content = `错误: ${event.message || '未知错误'}`
          message.isStreaming = false
        }
        break
    }
  }

  async function loadHistory(sid: string) {
    const request = beginRequest()
    isLoading.value = true
    error.value = null
    try {
      const response = await fetch(apiUrl(`api/chat/history/${sid}?limit=50`), {
        signal: request.controller.signal,
      })
      if (!isCurrent(request.generation)) return false
      if (!response.ok) {
        throw new Error(`HTTP error! status: ${response.status}`)
      }

      const data = await response.json()
      if (!isCurrent(request.generation)) return false
      const rawMessages: Array<{ role: string; content: string; timestamp?: number; sources?: SourceDocument[] }> = data.messages || []
      messages.value = rawMessages.map((m) => ({
        role: m.role as 'user' | 'assistant',
        content: m.content,
        timestamp: m.timestamp ? m.timestamp * 1000 : Date.now(),
        sources: Array.isArray(m.sources) ? m.sources : [],
      }))
      sessionId.value = sid
      return true
    } catch (e) {
      if (!isCurrent(request.generation)) return false
      error.value = '会话记录暂时无法加载，请稍后重试。'
      console.error('Load history error:', e)
      return false
    } finally {
      if (isCurrent(request.generation)) {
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
    cancelPending()
    messages.value = []
    sessionId.value = generateSessionId()
    error.value = null
    currentIntent.value = ''
    currentNode.value = ''
  }

  /**
   * Submit user feedback on an assistant message. Posts to /api/feedback with
   * the trace_id/message_id carried in the message metadata (needed by the eval
   * flywheel's on_negative_feedback arm). Marks the message as feedbackSubmitted
   * on success so the UI can disable the buttons. Returns true on success.
   */
  async function submitFeedback(
    msg: ChatMessage,
    feedbackType: 'THUMBS_UP' | 'THUMBS_DOWN' | 'CORRECTION' | 'FLAG',
    correctedAnswer?: string,
  ): Promise<boolean> {
    const messageId = msg.metadata?.message_id || ''
    const traceId = msg.metadata?.trace_id || ''
    const body: Record<string, string> = {
      session_id: sessionId.value,
      message_id: messageId,
      trace_id: traceId,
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
    loadHistory,
    clearMessages,
    newSession,
    submitFeedback,
  }
})

function generateSessionId(): string {
  return 'session_' + Math.random().toString(36).substring(2, 15) + '_' + Date.now().toString(36)
}
