<template>
  <div class="management-view sessions-view">
    <PageHeader title="会话历史" description="查看和管理历史对话记录">
      <div class="flex-row header-actions">
        <button class="btn-primary" @click="startNewSession" data-testid="session-new">
          <AppIcon name="plus" :size="16" />
          新建对话
        </button>
        <button class="flex-row btn-secondary" @click="loadSessions" data-testid="session-refresh">
          <AppIcon name="refresh" :size="16" />
          刷新
        </button>
      </div>
    </PageHeader>

    <p v-if="listError" role="alert" class="list-error" data-testid="session-error">{{ listError }}</p>
    <p v-if="!complete && loaded && !listError" class="list-warning" data-testid="session-warning">
      当前仅能显示部分会话，消息数可能暂不可用。请稍后刷新。
    </p>
    <EmptyState
      v-if="sessions.length === 0 && loaded && complete && !listError"
      data-testid="session-empty"
      icon="clock" title="暂无历史会话"
      description="开始新对话后，会话记录将显示在这里"
    >
      <button class="btn-primary" @click="startNewSession">
        <AppIcon name="plus" :size="16" />
        开始对话
      </button>
    </EmptyState>

    <div v-else class="record-grid sessions-grid" data-testid="session-grid">
      <div
        v-for="session in sessions"
        :key="session.session_id"
        class="record-card session-card"
        @click="openSession(session.session_id)"
        data-testid="session-card"
        :data-session-id="session.session_id"
      >
        <div class="flex-row session-header">
          <div class="flex-center session-icon">
            <AppIcon name="chat" :size="18" />
          </div>
          <div class="session-title-area">
            <div class="session-title">{{ session.title || session.session_id?.substring(0, 12) + '...' }}</div>
          </div>
          <button class="flex-center btn-delete" @click.stop="deleteSession(session.session_id)" title="删除会话" data-testid="session-delete">
            <AppIcon name="trash" :size="16" />
          </button>
        </div>

        <div class="session-body">
          <div class="session-stats">
            <div class="flex-column stat">
              <span class="stat-value">{{ session.message_count ?? '暂不可用' }}</span>
              <span class="stat-label">消息数</span>
            </div>
          </div>
        </div>

        <div class="record-footer session-footer">
          <span class="flex-row session-time">
            <AppIcon name="clock" :size="14" />
            {{ formatDate(session.created_at, true) }}
          </span>
          <span class="flex-row open-btn">
            打开
            <AppIcon :size="14">
              <path d="M5 12h14M12 5l7 7-7 7"/>
            </AppIcon>
          </span>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import EmptyState from '@/components/EmptyState.vue'
import PageHeader from '@/components/PageHeader.vue'
import AppIcon from '@/components/AppIcon.vue'
import { ref, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { useChatStore } from '@/stores/chat'
import { apiUrl } from '@/utils/api'
import { formatDate } from '@/utils/date'

const router = useRouter()
const chatStore = useChatStore()
const sessions = ref<any[]>([])
const listError = ref('')
const complete = ref(true)
const loaded = ref(false)
let listGeneration = 0

onMounted(loadSessions)

async function loadSessions() {
  const generation = ++listGeneration
  listError.value = ''
  try {
    const response = await fetch(apiUrl('api/sessions'))
    if (generation !== listGeneration) return
    if (!response.ok) throw new Error('会话列表暂时不可用，请稍后重试。')
    const data = await response.json()
    if (generation !== listGeneration) return
    sessions.value = data.sessions || []
    complete.value = data.complete !== false && !data.degraded
  } catch (e) {
    if (generation !== listGeneration) return
    listError.value = '会话列表暂时不可用，请稍后重试。'
    console.error('Load sessions error:', e)
  } finally {
    if (generation === listGeneration) loaded.value = true
  }
}

async function openSession(sessionId: string) {
  if (await chatStore.loadHistory(sessionId)) {
    router.push('/')
  } else if (chatStore.error) {
    listError.value = chatStore.error
  }
}

async function deleteSession(sessionId: string) {
  if (!confirm('确定删除此会话？此操作不可撤销。')) return

  try {
    const response = await fetch(apiUrl(`api/sessions/${sessionId}`), { method: 'DELETE' })
    if (!response.ok) throw new Error('会话删除未完成，请稍后重试。')
    await loadSessions()
  } catch (e) {
    listError.value = '会话删除未完成，请稍后重试。'
    console.error('Delete session error:', e)
  }
}

function startNewSession() {
  chatStore.newSession()
  router.push('/')
}

</script>

<style scoped>
.sessions-view {
  background: var(--neutral-50);
}

.btn-primary,
.btn-secondary {
  font-size: 14px;
}

.list-error { color: var(--error-500); }
.list-warning { color: var(--warning-500); }

.header-actions {
  gap: var(--spacing-sm);
}

.empty-state {
  --empty-icon-background: var(--neutral-200);
  --empty-description-margin: var(--spacing-lg);
  background: var(--neutral-100);
  border-radius: var(--radius-xl);
  box-shadow: var(--shadow-sm);
  border: 1px solid var(--neutral-200);
}

.sessions-grid {
  --record-min-width: 300px;
}

.session-card {
  background: var(--neutral-100);
  cursor: pointer;
}

.session-card:hover {
  border-color: var(--primary-300);
  transform: translateY(-2px);
}

.session-header {
  gap: var(--spacing-sm);
  margin-bottom: var(--spacing-md);
}

.session-icon {
  width: 36px;
  height: 36px;
  background: var(--primary-100);
  border-radius: var(--radius-md);
  color: var(--primary-500);
  flex-shrink: 0;
}

.session-title-area {
  flex: 1;
  min-width: 0;
}

.session-title {
  font-size: 14px;
  font-weight: 600;
  color: var(--neutral-800);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.btn-delete {
  width: 36px;
  height: 36px;
  border-radius: var(--radius-md);
  color: var(--neutral-400);
  background: transparent;
  flex-shrink: 0;
}

.btn-delete:hover {
  background: var(--error-100);
  color: var(--error-500);
}

.session-body {
  margin-bottom: var(--spacing-md);
}

.session-stats {
  display: flex;
  gap: var(--spacing-lg);
}

.stat-value {
  font-size: 20px;
  font-weight: 600;
  color: var(--neutral-800);
}

.stat-label {
  font-size: 12px;
  color: var(--neutral-500);
}

.session-time {
  gap: var(--spacing-xs);
  font-size: 12px;
  color: var(--neutral-500);
}

.open-btn {
  gap: var(--spacing-xs);
  font-size: 13px;
  font-weight: 500;
  color: var(--primary-500);
}

</style>
