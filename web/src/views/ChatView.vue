<template>
  <div class="chat-view">
    <div class="flex-column chat-container">
      <div class="flex-row chat-header">
        <div class="flex-row header-left">
          <h2>智能问答</h2>
        </div>
        <div class="flex-row header-actions">
          <div class="mode-toggle">
            <button
              :class="['flex-row mode-btn', { active: chatStore.mode === 'thinking' }]"
              @click="chatStore.mode = 'thinking'"
              title="深度思考模式：完整意图分析 + 文档评估 + 诊断回答"
              data-testid="mode-thinking"
            >
              <AppIcon :size="14">
                <path d="M12 2a8 8 0 0 1 8 8c0 3.4-2.1 6.3-5 7.5V20h-6v-2.5C6.1 16.3 4 13.4 4 10a8 8 0 0 1 8-8z"/>
                <path d="M10 22h4"/>
              </AppIcon>
              <span>深度</span>
            </button>
            <button
              :class="['flex-row mode-btn', { active: chatStore.mode === 'fast' }]"
              @click="chatStore.mode = 'fast'"
              title="快速模式：直接检索 + 生成回答"
              data-testid="mode-fast"
            >
              <AppIcon name="bolt" :size="14" />
              <span>快速</span>
            </button>
          </div>
          <button class="flex-center btn-icon" @click="useStream = !useStream" :title="useStream ? '流式输出已开启' : '流式输出已关闭'" data-testid="stream-toggle">
            <AppIcon name="bolt" :size="20" />
            <span class="stream-indicator" :class="{ active: useStream }"></span>
          </button>
          <button class="flex-row btn-new-session" @click="handleNewSession" title="新建会话" data-testid="new-session">
            <AppIcon name="plus" :size="16" />
            <span>新对话</span>
          </button>
        </div>
      </div>

      <div class="messages-area" ref="messagesRef">
        <div v-if="chatStore.messages.length === 0" class="flex-center welcome-message" data-testid="welcome">
          <div class="flex-center welcome-icon">
            <AppIcon stroke-width="1.5" name="layers" :size="36" />
          </div>
          <h3>欢迎使用智能知识问答系统</h3>
          <p>基于已上传知识库的智能检索与问答，支持多种文档格式。</p>
          <div class="quick-actions">
            <button class="quick-btn" @click="askQuestion('如何上传文档到知识库？')" data-testid="quick-q-1">上传文档</button>
            <button class="quick-btn" @click="askQuestion('支持哪些文档格式？')" data-testid="quick-q-2">文档格式</button>
            <button class="quick-btn" @click="askQuestion('你能帮我做什么？')" data-testid="quick-q-3">系统介绍</button>
          </div>
        </div>

        <div
          v-for="(msg, index) in chatStore.messages"
          :key="index"
          :class="['message', msg.role]"
          data-testid="message"
        >
          <div class="message-avatar">
            <div class="flex-center avatar-icon" :class="msg.role">
              <AppIcon v-if="msg.role === 'user'" :size="16">
                <path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2"/>
                <circle cx="12" cy="7" r="4"/>
              </AppIcon>
              <AppIcon v-else name="layers" :size="16" />
            </div>
          </div>
          <div class="message-body">
            <div class="flex-row message-header">
              <span class="message-role">{{ msg.role === 'user' ? '用户' : 'AI助手' }}</span>
              <span class="message-time" v-if="msg.timestamp">{{ formatTime(msg.timestamp) }}</span>
            </div>
            <div v-if="msg.isStreaming && !msg.content" class="stream-status">
              <div class="status-dot"></div>
              <span>{{ getStatusText() }}</span>
            </div>
            <div v-else-if="msg.content" class="message-content markdown-content" v-html="renderMarkdown(msg.content)"></div>
            <p v-if="msg.role === 'assistant' && !msg.isStreaming && msg.metadata?.generation_complete === false"
              class="completion-notice" data-testid="generation-incomplete" role="status">
              {{ msg.metadata.status === 'busy' ? '模型繁忙，可稍后重试。' : msg.metadata.reason === 'cancelled' ? '已停止，保留已显示内容。' : '回答未完成，可重试或补充资料。' }}
            </p>
            <div
              v-if="msg.role === 'assistant' && !msg.isStreaming && shouldShowModeCard(msg)"
              class="flex-row mode-card"
            >
              <p v-if="getIntentLabel(msg.intent)"><strong>对话类型：</strong>{{ getIntentLabel(msg.intent) }}</p>
              <p v-if="getProfileLabel(msg.metadata?.prompt_profile)"><strong>回答模式：</strong>{{ getProfileLabel(msg.metadata?.prompt_profile) }}</p>
              <p v-if="msg.metadata?.force_rag" class="mode-note">
                检测到专业问题，已自动切换到知识库检索模式。
              </p>
              <button
                v-if="msg.sources && msg.sources.length > 0"
                class="source-toggle-btn"
                @click="openSources(msg.sources)"
                data-testid="sources-toggle"
              >
                查看依据来源 ({{ msg.sources.length }})
              </button>
            </div>
            <div
              v-if="msg.role === 'assistant' && !msg.isStreaming && hasStructuredAnswer(msg)"
              class="structured-answer-card"
            >
              <h4>结构化回答</h4>
              <p v-if="msg.structuredAnswer?.summary"><strong>{{ sectionLabel(msg, 0) }}：</strong>{{ msg.structuredAnswer?.summary }}</p>
              <p v-if="msg.structuredAnswer?.notes"><strong>{{ sectionLabel(msg, 3) }}：</strong>{{ msg.structuredAnswer?.notes }}</p>
              <p v-if="msg.structuredAnswer?.gaps"><strong>{{ sectionLabel(msg, 5) }}：</strong>{{ msg.structuredAnswer?.gaps }}</p>
            </div>
            <div class="message-footer" v-if="msg.role === 'assistant' && !msg.isStreaming && msg.processingTime">
              <span class="processing-time">{{ msg.processingTime.toFixed(0) }}ms</span>
            </div>
            <div
              v-if="msg.role === 'assistant' && !msg.isStreaming"
              class="flex-row feedback-row"
              data-testid="feedback-row"
            >
              <span v-if="msg.feedbackSubmitted" class="feedback-done" data-testid="feedback-done">已反馈</span>
              <template v-else>
                <button
                  v-for="option in feedbackOptions" :key="option.type"
                  class="feedback-btn" :title="option.label" :data-testid="'feedback-' + option.id"
                  @click="submitFeedback(msg, option.type)"
                >
                  <AppIcon :name="'thumbs-' + option.id" :size="14" />
                </button>
              </template>
              <button class="feedback-btn feedback-correct-btn" title="提交纠正" data-testid="feedback-correct-open" @click="openCorrection(msg)">纠错</button>
              <span v-if="msg.correctionStatus" data-testid="correction-status">
                <span :data-testid="!msg.feedbackSubmitted ? 'feedback-done' : undefined">{{ msg.correctionStatus === 'active' ? '纠错已生效' : msg.correctionStatus === 'disabled' ? '纠错已停用' : '纠错待审核' }}</span>
              </span>
            </div>
            <CorrectionForm
              v-if="msg.role === 'assistant' && !msg.isStreaming && correctingMessage === msg"
              :question="correctionQuestion" :original-answer="msg.content" :session-id="chatStore.sessionId"
              :message-id="msg.metadata?.message_id || ''" :trace-id="msg.metadata?.trace_id || ''"
              @cancel="correctingMessage = null" @saved="record => correctionSaved(msg, record)"
            />
          </div>
        </div>

        <div v-if="chatStore.isLoading && !chatStore.isStreaming" class="message assistant typing">
          <div class="message-avatar">
            <div class="flex-center avatar-icon assistant">
              <AppIcon name="layers" :size="16" />
            </div>
          </div>
          <div class="message-body">
            <div class="typing-indicator">
              <span></span><span></span><span></span>
            </div>
          </div>
        </div>
      </div>

      <div class="input-area">
        <div class="input-wrapper">
          <textarea
            v-model="inputText"
            @keydown.enter.exact.prevent="handleSend"
            :placeholder="uploadStore.isUploading ? '文档上传中，请稍候...' : '输入您的问题，按 Enter 发送...'"
            rows="1"
            ref="textareaRef"
            :disabled="busy"
            maxlength="2000"
            data-testid="chat-input"
          ></textarea>
          <div class="flex-row input-actions">
            <div class="left-actions">
              <span class="char-count">{{ inputText.length }} / 2000</span>
            </div>
            <div class="right-actions">
              <button v-if="chatStore.isStreaming" class="flex-row btn-send" @click="chatStore.stopStreaming()" data-testid="chat-stop">停止</button>
              <button v-else
                class="flex-row btn-send"
                @click="handleSend"
                :disabled="!inputText.trim() || busy"
                data-testid="chat-send"
              >
                <span>发送</span>
                <AppIcon :size="15">
                  <path d="M22 2L11 13M22 2l-7 20-4-9-9-4 20-7z"/>
                </AppIcon>
              </button>
            </div>
          </div>
        </div>
      </div>
    </div>

    <transition name="slide">
      <div v-if="showSources && sources.length > 0" class="flex-column sources-panel" data-testid="sources-panel">
        <div class="flex-row sources-header">
          <h3>
            <AppIcon name="file" :size="18" />
            参考来源
          </h3>
          <button class="flex-center btn-icon-sm btn-close" @click="showSources = false">
            <AppIcon :size="16">
              <path d="M18 6L6 18M6 6l12 12"/>
            </AppIcon>
          </button>
        </div>
        <div class="source-list">
          <label v-if="downloadNeedsKey" class="source-auth">
            管理员密钥
            <input v-model="sourceAdminKey" type="password" autocomplete="off" data-testid="source-admin-key" placeholder="用于下载原件" />
          </label>
          <p v-if="downloadError" class="source-error" role="alert" data-testid="source-download-error">{{ downloadError }}</p>
          <div v-for="(source, i) in sources" :key="i" class="source-item" data-testid="source-item">
            <div class="flex-row source-header">
              <span class="flex-center source-number">{{ i + 1 }}</span>
              <span class="source-title">{{ source.title || '知识库文档' }}</span>
            </div>
            <span v-if="source.source?.startsWith('correction:')" class="source-correction" data-testid="correction-source">参考了人工纠错 · {{ source.source }}</span>
            <p v-else class="source-filename">{{ source.source || '来源未记录' }}</p>
            <div class="source-location" data-testid="source-location">
              <span v-if="source.page">第 {{ source.page }} 页</span>
              <span v-if="source.section">{{ source.section }}</span>
              <span v-if="source.chunk_id">片段 {{ source.chunk_id }}</span>
              <span v-if="source.file_hash" :title="source.file_hash">内容版本 {{ source.file_hash.slice(0, 12) }}</span>
            </div>
            <div class="source-content">{{ truncateText(source.content, 150) }}</div>
            <details class="source-excerpt"><summary data-testid="source-expand">{{ source.source?.startsWith('correction:') ? '查看纠错依据' : '展开证据摘录' }}</summary><p data-testid="source-excerpt">{{ source.content }}</p></details>
            <button v-if="source.original_available && source.document_id && source.file_hash" class="source-toggle-btn" data-testid="source-download" :disabled="downloadBusy !== null" @click="downloadOriginal(source, i)">{{ downloadBusy === i ? '下载中…' : '下载引用版本原件' }}</button>
            <div class="flex-row source-meta" v-if="source.score != null" data-testid="source-score">
              <span class="relevance-score">相关度: {{ formatSourceScore(source.score) }}</span>
            </div>
          </div>
        </div>
      </div>
    </transition>
  </div>
</template>

<script setup lang="ts">
import AppIcon from '@/components/AppIcon.vue'
import { ref, computed, nextTick, watch, onMounted } from 'vue'
import { useChatStore, type SourceDocument, type ChatMessage } from '@/stores/chat'
import { useUploadStore } from '@/stores/upload'
import { useToast } from '@/stores/toast'
import { marked } from 'marked'
import DOMPurify from 'dompurify'
import CorrectionForm from '@/components/CorrectionForm.vue'
import { apiUrl } from '@/utils/api'

const chatStore = useChatStore()
const uploadStore = useUploadStore()
const toast = useToast()
const busy = computed(() => chatStore.isLoading || chatStore.isStreaming || uploadStore.isUploading)

const inputText = ref('')
const messagesRef = ref<HTMLElement | null>(null)
const textareaRef = ref<HTMLTextAreaElement | null>(null)
const showSources = ref(false)
const sources = ref<SourceDocument[]>([])
const sourceAdminKey = ref('')
const downloadNeedsKey = ref(false)
const downloadError = ref('')
const downloadBusy = ref<number | null>(null)

watch(showSources, (visible) => {
  if (!visible) {
    sourceAdminKey.value = ''
    downloadNeedsKey.value = false
    downloadError.value = ''
  }
})

async function downloadOriginal(source: SourceDocument, index: number) {
  if (!/^[A-Za-z0-9_-]{1,64}$/.test(source.document_id || '') || !/^[a-f0-9]{64}$/.test(source.file_hash || '')) return
  downloadBusy.value = index
  downloadError.value = ''
  try {
    const response = await fetch(apiUrl(`api/documents/${encodeURIComponent(source.document_id!)}/original?file_hash=${encodeURIComponent(source.file_hash!)}`), {
      headers: sourceAdminKey.value ? { 'X-Admin-Key': sourceAdminKey.value } : {},
    })
    if (response.status === 401 || response.status === 403) {
      downloadNeedsKey.value = true
      downloadError.value = '下载原件需要有效的管理员密钥，请输入后重试。'
      return
    }
    if (!response.ok) {
      downloadError.value = response.status === 409 ? '原件与引用版本不一致，无法下载。' : response.status === 404 ? '该引用的原件已不可用。' : '原件暂时无法下载，请稍后重试。'
      return
    }
    const url = URL.createObjectURL(await response.blob())
    const link = document.createElement('a')
    link.href = url
    link.download = source.source?.split(/[\\/]/).pop() || 'original'
    link.click()
    URL.revokeObjectURL(url)
  } catch {
    downloadError.value = '原件暂时无法下载，请稍后重试。'
  } finally {
    downloadBusy.value = null
  }
}
const useStream = ref(true)
const feedbackOptions = [
  { id: 'up', label: '有帮助', type: 'THUMBS_UP' },
  { id: 'down', label: '无帮助', type: 'THUMBS_DOWN' },
] as const
const correctingMessage = ref<ChatMessage | null>(null)
const correctionQuestion = ref('')

// Markdown render cache
const mdCache = new Map<string, string>()

// Configure marked
marked.setOptions({
  breaks: true,
  gfm: true,
})

onMounted(autoResizeTextarea)

function renderMarkdown(text: string): string {
  if (!text) return ''
  const cached = mdCache.get(text)
  if (cached) return cached
  try {
    const rawHtml = marked.parse(text) as string
    const result = DOMPurify.sanitize(rawHtml, {
      ALLOWED_TAGS: [
        'p', 'br', 'strong', 'em', 'u', 's', 'code', 'pre',
        'ul', 'ol', 'li', 'a', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6',
        'blockquote', 'table', 'thead', 'tbody', 'tr', 'th', 'td', 'hr'
      ],
      ALLOWED_ATTR: ['href', 'target', 'rel']
    })
    mdCache.set(text, result)
    if (mdCache.size > 200) {
      const firstKey = mdCache.keys().next().value
      if (firstKey) mdCache.delete(firstKey)
    }
    return result
  } catch {
    console.error('Markdown sanitization failed; rendering escaped plain text')
    return escapeHtml(text)
  }
}

function escapeHtml(text: string): string {
  const entities: Record<string, string> = {
    '&': '&amp;',
    '<': '&lt;',
    '>': '&gt;',
    '"': '&quot;',
    "'": '&#39;',
  }
  return text.replace(/[&<>"']/g, (character) => entities[character])
}

function formatTime(timestamp: number): string {
  return new Date(timestamp).toLocaleTimeString('zh-CN', {
    hour: '2-digit',
    minute: '2-digit',
  })
}

function formatSourceScore(score: number): string {
  if (Number.isFinite(score) && score >= 0 && score <= 1) {
    return `${(score * 100).toFixed(1)}%`
  }
  return Number.isFinite(score) ? score.toFixed(4) : '不可用'
}

function truncateText(text: string, maxLength: number): string {
  if (!text) return ''
  return text.length > maxLength ? text.substring(0, maxLength) + '...' : text
}

function getStatusText(): string {
  const node = chatStore.currentNode
  const intent = chatStore.currentIntent

  if (node === 'agent') return '正在分析问题...'
  if (node === 'retrieve') return '正在检索知识库...'
  if (node === 'rewrite') return '正在优化查询...'
  if (node === 'generate') return '正在生成回答...'
  if (node === 'fast_generate') return '快速生成回答中...'
  if (intent === 'general_chat') return '正在思考...'
  return '处理中...'
}

function autoResizeTextarea() {
  if (textareaRef.value) {
    textareaRef.value.style.height = 'auto'
    textareaRef.value.style.height = Math.min(textareaRef.value.scrollHeight, 150) + 'px'
  }
}

watch(inputText, autoResizeTextarea)

async function handleSend() {
  const text = inputText.value.trim()
  if (!text || busy.value) return

  inputText.value = ''
  autoResizeTextarea()
  sources.value = []
  showSources.value = false

  try {
    if (useStream.value) {
      await chatStore.sendMessageStream(text)
      syncSourcesFromLatestAssistant()
    } else {
      const response = await chatStore.sendMessage(text)
      if (response?.sources?.length) {
        openSources(response.sources)
      }
    }
  } catch (e) {
    console.error('Send failed:', e)
  }

  await nextTick()
  scrollToBottom()
}

function askQuestion(question: string) {
  inputText.value = question
  handleSend()
}

function hasStructuredAnswer(msg: ChatMessage): boolean {
  const answer = msg.structuredAnswer
  return Boolean(answer && (
    answer.summary || answer.notes || answer.gaps ||
    answer.details?.length || answer.steps?.length || answer.sources?.length
  ))
}

// 老会话可能没有领域配置返回的栏目标题。
const neutralSections: Record<number, string> = { 0: '摘要', 3: '补充说明', 5: '信息缺口' }

function sectionLabel(msg: ChatMessage, index: number): string {
  const labels = msg.metadata?.section_labels
  return Array.isArray(labels) && index < labels.length ? labels[index] : neutralSections[index] || ''
}

function getIntentLabel(intent?: string): string {
  if (!intent) return ''
  if (intent === 'general_chat') return '普通咨询'
  if (intent === 'rag_query') return '知识库问答'
  if (intent === 'degraded') return '降级服务'
  return ''
}

function getProfileLabel(profile?: string): string {
  if (!profile) return ''
  if (profile.endsWith('_identity_v1')) return '身份介绍'
  if (profile.endsWith('_general_v1')) return '通用咨询'
  if (profile.endsWith('_fast_v1')) return '快速检索模式'
  return '知识库问答'
}

function shouldShowModeCard(msg: ChatMessage): boolean {
  return Boolean(
    getIntentLabel(msg.intent) ||
    getProfileLabel(msg.metadata?.prompt_profile) ||
    msg.metadata?.force_rag ||
    (msg.sources && msg.sources.length > 0)
  )
}

function openSources(list: SourceDocument[]) {
  sources.value = list
  showSources.value = true
}

function syncSourcesFromLatestAssistant() {
  const lastAssistant = [...chatStore.messages].reverse().find(m => m.role === 'assistant')
  if (lastAssistant?.sources?.length) openSources(lastAssistant.sources)
}

function handleNewSession() {
  chatStore.newSession()
  sources.value = []
  showSources.value = false
}

function scrollToBottom() {
  if (messagesRef.value) {
    messagesRef.value.scrollTop = messagesRef.value.scrollHeight
  }
}

async function submitFeedback(msg: ChatMessage, type: 'THUMBS_UP' | 'THUMBS_DOWN' | 'FLAG') {
  if (msg.feedbackSubmitted) return
  if (await chatStore.submitFeedback(msg, type)) {
    toast.show('反馈已提交', 'success')
  } else {
    toast.show('反馈提交失败，请重试', 'error')
  }
}

function openCorrection(msg: ChatMessage) {
  const index = chatStore.messages.indexOf(msg)
  correctionQuestion.value = chatStore.messages.slice(0, index).reverse().find(item => item.role === 'user')?.content || ''
  correctingMessage.value = msg
}

function correctionSaved(msg: ChatMessage, record: { id: string; status: string }) {
  msg.correctionStatus = record.status
  correctingMessage.value = null
  toast.show(record.status === 'active' ? '纠错已生效，后续匹配问题将参考此示例' : '纠错已保存，等待管理员审核', 'success')
}

// Auto scroll when messages change or content streams
watch(
  () => ({
    len: chatStore.messageCount,
    lastContent: chatStore.lastMessage?.content,
  }),
  () => {
    nextTick(scrollToBottom)
  }
)
</script>

<style scoped>
.source-auth { display: grid; gap: 6px; margin-bottom: 12px; font-size: 13px; }
.source-auth input { min-width: 0; padding: 8px; border: 1px solid var(--border-color); border-radius: 6px; }
.source-error { color: #b42318; font-size: 13px; overflow-wrap: anywhere; }
.source-filename, .source-location { color: var(--text-secondary); font-size: 12px; overflow-wrap: anywhere; }
.source-location { display: flex; flex-wrap: wrap; gap: 4px 10px; margin-bottom: 10px; }
.source-excerpt { margin: 10px 0; font-size: 13px; }
.source-excerpt summary { cursor: pointer; color: var(--primary-color); }
.source-excerpt p { white-space: pre-wrap; overflow-wrap: anywhere; max-height: 320px; overflow-y: auto; line-height: 1.7; }
.source-correction { display: block; overflow-wrap: anywhere; font-size: 12px; }

.chat-view {
  display: flex;
  height: 100%;
  gap: 0;
}

.chat-container {
  flex: 1;
  background: var(--neutral-50);
  overflow: hidden;
}

.chat-header,
.sources-header {
  justify-content: space-between;
  padding: var(--spacing-md) var(--spacing-lg);
  border-bottom: 1px solid var(--neutral-200);
}

.chat-header {
  background: var(--neutral-50);
}

.header-left {
  gap: var(--spacing-md);
}

.chat-header h2 {
  font-size: 18px;
  font-weight: 600;
  margin: 0;
}

.header-actions {
  gap: var(--spacing-sm);
}

.mode-toggle {
  display: flex;
  border: 1px solid var(--neutral-200);
  border-radius: var(--radius-md);
  overflow: hidden;
  background: var(--neutral-100);
}

.mode-btn {
  gap: 4px;
  padding: 4px 10px;
  border: none;
  background: transparent;
  color: var(--neutral-500);
  font-size: 12px;
  font-weight: 500;
  cursor: pointer;
}

.mode-btn:hover {
  color: var(--neutral-700);
  background: var(--neutral-200);
}

.mode-btn.active {
  background: linear-gradient(135deg, var(--primary-500), var(--primary-600));
  color: white;
}

.mode-btn.active:hover {
  background: linear-gradient(135deg, var(--primary-600), var(--primary-700));
}

.btn-icon {
  width: 36px;
  height: 36px;
  border-radius: var(--radius-md);
  background: transparent;
  color: var(--neutral-600);
  position: relative;
}

.btn-icon:hover {
  background: var(--neutral-100);
  color: var(--neutral-900);
}

.stream-indicator {
  position: absolute;
  bottom: 4px;
  right: 4px;
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: var(--neutral-400);
  transition: background var(--transition-fast);
}

.stream-indicator.active {
  background: var(--success-500);
  box-shadow: 0 0 6px var(--success-500);
}

.btn-new-session {
  gap: 4px;
  padding: 4px 12px;
  border-radius: var(--radius-md);
  background: var(--neutral-100);
  color: var(--neutral-600);
  font-size: 12px;
  font-weight: 500;
  border: 1px solid var(--neutral-200);
}

.btn-new-session:hover {
  background: var(--primary-50);
  border-color: var(--primary-300);
  color: var(--primary-600);
}

.messages-area {
  flex: 1;
  overflow-y: auto;
  padding: var(--spacing-lg);
}

.welcome-message {
  flex-direction: column;
  height: 100%;
  text-align: center;
  padding: var(--spacing-2xl);
}

.welcome-icon {
  width: 72px;
  height: 72px;
  background: linear-gradient(135deg, var(--primary-100), var(--primary-200));
  border-radius: 20px;
  margin-bottom: var(--spacing-lg);
  box-shadow: 0 4px 12px rgba(99, 102, 241, 0.15);
}

.welcome-icon svg {
  color: var(--primary-500);
}

.welcome-message h3 {
  font-size: 22px;
  font-weight: 700;
  margin-bottom: 8px;
  color: var(--neutral-800);
}

.welcome-message p {
  color: var(--neutral-500);
  margin-bottom: var(--spacing-xl);
  font-size: 14px;
}

.quick-actions {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
  justify-content: center;
}

.quick-btn {
  padding: 8px 16px;
  background: var(--neutral-50);
  border: 1px solid var(--neutral-200);
  border-radius: 999px;
  color: var(--neutral-700);
  font-size: 13px;
  box-shadow: 0 1px 2px rgba(0, 0, 0, 0.04);
}

.quick-btn:hover {
  background: var(--primary-50);
  border-color: var(--primary-200);
  color: var(--primary-600);
  box-shadow: 0 2px 6px rgba(99, 102, 241, 0.12);
}

.message {
  display: flex;
  gap: 10px;
  margin-bottom: 16px;
  animation: fadeIn 0.3s ease;
}

@keyframes fadeIn {
  from {
    opacity: 0;
    transform: translateY(10px);
  }
  to {
    opacity: 1;
    transform: translateY(0);
  }
}

.message.user {
  flex-direction: row-reverse;
}

.message-avatar {
  flex-shrink: 0;
  margin-top: 2px;
}

.avatar-icon {
  width: 32px;
  height: 32px;
  border-radius: var(--radius-lg);
  box-shadow: 0 1px 3px rgba(0, 0, 0, 0.08);
}

.avatar-icon.user {
  background: linear-gradient(135deg, var(--primary-400), var(--primary-600));
  color: white;
}

.avatar-icon.assistant {
  background: linear-gradient(135deg, var(--primary-100), var(--primary-200));
  color: var(--primary-500);
}

.message-body {
  max-width: 75%;
  min-width: 0;
}

.message.user .message-body {
  align-items: flex-end;
}

.message-header {
  gap: var(--spacing-sm);
  margin-bottom: 4px;
}

.message.user .message-header {
  flex-direction: row-reverse;
}

.message-role {
  font-size: 12px;
  font-weight: 600;
  color: var(--neutral-500);
  letter-spacing: 0.02em;
}

.message-time {
  font-size: 11px;
  color: var(--neutral-400);
}

.message-content {
  padding: 10px 14px;
  border-radius: 12px;
  background: var(--neutral-100);
  color: var(--neutral-800);
  font-size: 14px;
  line-height: 1.6;
  word-break: break-word;
}

.message.user .message-content {
  background: linear-gradient(135deg, var(--primary-500), var(--primary-600));
  color: white;
  border-bottom-right-radius: 4px;
  box-shadow: 0 1px 4px rgba(59, 130, 246, 0.2);
}

.message.assistant .message-content {
  border-bottom-left-radius: 4px;
  border: 1px solid var(--neutral-200);
}

.message-footer {
  margin-top: var(--spacing-xs);
  text-align: right;
}

.mode-card {
  margin-top: 8px;
  padding: 8px 12px;
  border-radius: 8px;
  border: 1px solid var(--neutral-200);
  background: var(--neutral-100);
  gap: 8px;
  flex-wrap: wrap;
}

.mode-card p {
  margin: 0;
  font-size: 11px;
  color: var(--neutral-500);
}

.mode-card strong {
  color: var(--neutral-700);
}

.mode-note {
  color: #92400e !important;
}

.source-toggle-btn {
  font-size: 11px;
  line-height: 1;
  padding: 4px 10px;
  border-radius: 999px;
  background: var(--neutral-50);
  color: var(--primary-600);
  border: 1px solid var(--primary-200);
}

.source-toggle-btn:hover {
  background: var(--primary-50);
  border-color: var(--primary-300);
}

.feedback-row {
  gap: 6px;
  margin-top: 8px;
}

.feedback-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  font-size: 11px;
  line-height: 1;
  padding: 4px 8px;
  border-radius: 999px;
  background: var(--neutral-50);
  color: var(--neutral-500);
  border: 1px solid var(--neutral-200);
  cursor: pointer;
}

.feedback-btn:hover {
  background: var(--primary-50);
  color: var(--primary-600);
  border-color: var(--primary-300);
}

.feedback-correct-btn {
  padding: 4px 10px;
}

.feedback-done {
  font-size: 11px;
  color: var(--success-500);
  font-weight: 500;
}

.correction-box {
  margin-top: 8px;
  padding: 10px;
  border-radius: 8px;
  border: 1px solid var(--primary-200);
  background: var(--primary-50);
}

.structured-answer-card {
  margin-top: 8px;
  padding: 10px 12px;
  border-radius: 8px;
  border: 1px solid var(--primary-200);
  background: var(--primary-50);
}

.structured-answer-card h4 {
  margin: 0 0 6px;
  font-size: 12px;
  color: var(--primary-500);
  font-weight: 600;
}

.structured-answer-card p {
  margin: 4px 0;
  font-size: 12px;
  color: var(--neutral-700);
  line-height: 1.5;
}

.completion-notice {
  color: var(--text-secondary);
  border-left: 3px solid #d39b34;
  padding-left: 10px;
  font-size: 0.875rem;
}

.processing-time {
  font-size: 11px;
  color: var(--neutral-400);
}

.typing-indicator {
  display: flex;
  gap: 5px;
  padding: 10px 14px;
}

.typing-indicator span {
  width: 7px;
  height: 7px;
  background: var(--primary-400);
  border-radius: 50%;
  animation: bounce 1.4s infinite ease-in-out;
}

.typing-indicator span:nth-child(1) { animation-delay: 0s; }
.typing-indicator span:nth-child(2) { animation-delay: 0.2s; }
.typing-indicator span:nth-child(3) { animation-delay: 0.4s; }

@keyframes bounce {
  0%, 80%, 100% {
    transform: scale(0.8);
    opacity: 0.4;
  }
  40% {
    transform: scale(1.1);
    opacity: 1;
  }
}

.stream-status {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  padding: 6px 14px;
  background: var(--primary-50);
  border-radius: 10px;
  font-size: 13px;
  color: var(--primary-500);
  border: 1px solid var(--primary-200);
}

.status-dot {
  width: 7px;
  height: 7px;
  background: var(--primary-500);
  border-radius: 50%;
  animation: pulse 1.5s infinite;
}

@keyframes pulse {
  0%, 100% { opacity: 1; }
  50% { opacity: 0.3; }
}

.input-area {
  padding: 12px 20px 20px;
  border-top: 1px solid var(--neutral-200);
  background: var(--neutral-50);
}

.input-wrapper {
  background: var(--neutral-50);
  border: 1px solid var(--neutral-200);
  border-radius: 16px;
  overflow: hidden;
  transition: border-color var(--transition-fast), box-shadow var(--transition-fast);
}

.input-wrapper:focus-within {
  border-color: var(--primary-400);
  box-shadow: 0 0 0 3px rgba(59, 130, 246, 0.1);
}

textarea {
  width: 100%;
  padding: 12px 16px 4px;
  border: none;
  background: transparent;
  resize: none;
  font-size: 14px;
  line-height: 1.6;
  outline: none;
  min-height: 24px;
  max-height: 150px;
  color: var(--neutral-800);
}

.input-actions {
  justify-content: space-between;
  padding: 6px 12px 10px;
}

.char-count {
  font-size: 11px;
  color: var(--neutral-400);
}

.btn-send {
  gap: 6px;
  padding: 8px 16px;
  background: linear-gradient(135deg, var(--primary-500), var(--primary-600));
  color: white;
  border-radius: 10px;
  font-weight: 500;
  font-size: 13px;
  box-shadow: 0 1px 3px rgba(59, 130, 246, 0.2);
}

.btn-send:hover:not(:disabled) {
  transform: translateY(-1px);
  box-shadow: 0 3px 8px rgba(59, 130, 246, 0.3);
}

.btn-send:active:not(:disabled) {
  transform: translateY(0);
}

.btn-send:disabled {
  opacity: 0.4;
  cursor: not-allowed;
}

.sources-panel {
  width: 320px;
  background: var(--neutral-50);
  border-left: 1px solid var(--neutral-200);
  overflow: hidden;
}

.sources-header h3 {
  display: flex;
  align-items: center;
  gap: var(--spacing-sm);
  font-size: 14px;
  font-weight: 600;
  margin: 0;
}

.sources-header h3 svg {
  color: var(--neutral-500);
}

.btn-close:hover {
  background: var(--neutral-100);
}

.source-list {
  flex: 1;
  overflow-y: auto;
  padding: var(--spacing-md);
}

.source-item {
  padding: var(--spacing-md);
  background: var(--neutral-50);
  border-radius: var(--radius-md);
  margin-bottom: var(--spacing-sm);
  border: 1px solid var(--neutral-100);
}

.source-header {
  gap: var(--spacing-sm);
  margin-bottom: var(--spacing-sm);
}

.source-number {
  width: 20px;
  height: 20px;
  background: var(--primary-100);
  color: var(--primary-600);
  border-radius: 50%;
  font-size: 12px;
  font-weight: 600;
}

.source-title {
  font-size: 13px;
  font-weight: 500;
  color: var(--neutral-700);
}

.source-content {
  font-size: 12px;
  color: var(--neutral-600);
  line-height: 1.6;
  margin-bottom: var(--spacing-sm);
}

.relevance-score {
  font-size: 11px;
  color: var(--neutral-500);
}

.slide-enter-active,
.slide-leave-active {
  transition: all var(--transition-normal);
}

.slide-enter-from,
.slide-leave-to {
  transform: translateX(100%);
  opacity: 0;
}

@media (max-width: 768px) {
  .sources-panel {
    position: fixed;
    right: 0;
    top: 0;
    bottom: 0;
    z-index: 50;
    box-shadow: var(--shadow-xl);
  }
}
</style>
