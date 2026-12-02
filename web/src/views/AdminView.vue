<template>
  <div class="management-view admin-view">
    <PageHeader title="系统管理" description="监控系统状态、熔断器和性能指标">
      <div class="header-actions">
        <button class="flex-row btn-secondary" @click="refreshAll" data-testid="admin-refresh">
          <AppIcon name="refresh" :size="18" />
          刷新
        </button>
      </div>
    </PageHeader>

    <div class="section" data-testid="admin-section-health">
      <div class="flex-row section-header">
        <h2>
          <AppIcon :size="20">
            <path d="M22 12h-4l-3 9L9 3l-3 9H2"/>
          </AppIcon>
          系统健康状态
        </h2>
        <span class="overall-status" :class="overallHealth">
          {{ getStatusLabel(overallHealth) }}
        </span>
      </div>
      <div class="health-grid">
        <div
          v-for="(service, name) in healthData.services"
          :key="name"
          class="health-card"
          :class="service.status"
        >
          <div class="flex-center health-icon">
            <AppIcon v-if="service.status === 'healthy'" name="success" :size="20" />
            <AppIcon v-else-if="service.status === 'degraded'" :size="20">
              <path d="M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"/>
              <line x1="12" y1="9" x2="12" y2="13"/>
              <line x1="12" y1="17" x2="12.01" y2="17"/>
            </AppIcon>
            <AppIcon v-else-if="service.status === 'ready' || service.status === 'cold'" fill="currentColor" stroke="none" :size="20">
              <circle cx="12" cy="12" r="5"/>
            </AppIcon>
            <AppIcon v-else name="error" :size="20" />
          </div>
          <div class="health-info">
            <div class="service-name">{{ formatServiceName(name) }}</div>
            <div class="service-status">{{ getStatusLabel(service.status) }}</div>
            <div class="service-circuit" v-if="service.circuit">
              熔断器: {{ service.circuit }}
            </div>
          </div>
        </div>
        <div v-if="Object.keys(healthData.services || {}).length === 0" class="no-data">
          暂无服务状态数据
        </div>
      </div>
    </div>

    <div class="section" data-testid="admin-section-circuits">
      <div class="flex-row section-header">
        <h2>
          <AppIcon :size="20">
            <rect x="3" y="3" width="18" height="18" rx="2" ry="2"/>
            <line x1="9" y1="9" x2="15" y2="15"/>
            <line x1="15" y1="9" x2="9" y2="15"/>
          </AppIcon>
          熔断器状态
        </h2>
      </div>
      <div class="flex-column circuit-list">
        <div v-for="(stats, name) in circuitBreakers" :key="name" class="flex-row circuit-item">
          <div class="flex-row circuit-info">
            <span class="circuit-name">{{ name }}</span>
            <span class="circuit-state" :class="stats.state">{{ getStateLabel(stats.state) }}</span>
          </div>
          <div class="circuit-stats">
            <div class="flex-column stat-item">
              <span class="stat-label">成功</span>
              <span class="stat-value success">{{ stats.successful_calls || 0 }}</span>
            </div>
            <div class="flex-column stat-item">
              <span class="stat-label">失败</span>
              <span class="stat-value error">{{ stats.failed_calls || 0 }}</span>
            </div>
            <div class="flex-column stat-item">
              <span class="stat-label">失败率</span>
              <span class="stat-value">{{ getFailureRate(stats) }}%</span>
            </div>
          </div>
          <button
            class="btn-reset"
            @click="resetCircuitBreaker(name)"
            :disabled="stats.state === 'closed'"
            data-testid="circuit-reset"
          >
            重置
          </button>
        </div>
        <div v-if="Object.keys(circuitBreakers || {}).length === 0" class="no-data">
          暂无熔断器数据
        </div>
      </div>
    </div>

    <div class="section" data-testid="admin-credentials">
      <label for="admin-key">管理凭据</label>
      <input id="admin-key" v-model="adminKey" type="password" autocomplete="off"
        placeholder="需要管理权限时填写" data-testid="admin-key" />
      <p class="credential-note">仅在当前页面使用，离开后清除。</p>
      <p v-if="adminError" role="alert" class="operation-error" data-testid="admin-error">{{ adminError }}</p>
    </div>

    <div class="section" data-testid="admin-section-degradation">
      <div class="flex-row section-header">
        <h2>
          <AppIcon name="settings" :size="20" />
          降级模式
        </h2>
      </div>
      <div class="flex-column degradation-control">
        <div class="mode-options">
          <button
            v-for="mode in degradationModes"
            :key="mode.value"
            class="flex-column mode-btn"
            :class="{ active: degradationMode === mode.value }"
            @click="setDegradationMode(mode.value)"
            :disabled="adminBusy"
            :data-testid="'degradation-mode-' + mode.value"
          >
            <span class="mode-icon">{{ mode.icon }}</span>
            <span class="mode-label">{{ mode.label }}</span>
          </button>
        </div>
      </div>
    </div>

    <div class="section" data-testid="admin-section-metrics">
      <div class="flex-row section-header">
        <h2>
          <AppIcon :size="20">
            <line x1="18" y1="20" x2="18" y2="10"/>
            <line x1="12" y1="20" x2="12" y2="4"/>
            <line x1="6" y1="20" x2="6" y2="14"/>
          </AppIcon>
          系统指标
        </h2>
      </div>
      <div class="metrics-grid">
        <div v-for="card in metricCards" :key="card.type" class="metric-card">
          <div class="flex-center metric-icon" :class="card.type">
            <AppIcon :name="card.icon" :size="24" />
          </div>
          <div class="flex-column metric-info">
            <div class="metric-value">{{ card.value }}</div>
            <div class="metric-label">{{ card.label }}</div>
          </div>
        </div>
      </div>
      <div v-if="!metrics.memory && !metrics.gc" class="no-data">
        暂无指标数据
      </div>
    </div>
    <CorrectionManager :admin-key="adminKey" />
  </div>
</template>

<script setup lang="ts">
import PageHeader from '@/components/PageHeader.vue'
import AppIcon from '@/components/AppIcon.vue'
import { ref, computed, onMounted, onUnmounted } from 'vue'
import { apiUrl } from '@/utils/api'
import CorrectionManager from '@/components/CorrectionManager.vue'

const healthData = ref<any>({ services: {} })
const circuitBreakers = ref<any>({})
const degradationMode = ref('full')
const metrics = ref<any>({})
const adminKey = ref('')
const adminError = ref('')
const adminBusy = ref(false)

const metricCards = computed(() => {
  const { memory, gc, uptime } = metrics.value
  const cards = []
  if (memory?.rss_mb) {
    cards.push({ type: 'memory', icon: 'memory', label: '内存使用 (RSS)', value: memory.rss_mb.toFixed(1) + ' MB' })
  }
  if (memory?.vms_mb) {
    cards.push({ type: 'virtual', icon: 'database', label: '虚拟内存', value: memory.vms_mb.toFixed(1) + ' MB' })
  }
  if (gc) {
    const count = Object.values(gc).reduce<number>((sum, stats: any) => sum + (stats?.collections || 0), 0)
    cards.push({ type: 'gc', icon: 'activity', label: 'GC 次数', value: gc.collections ?? count })
  }
  if (uptime) cards.push({ type: 'uptime', icon: 'clock', label: '运行时间', value: formatUptime(uptime) })
  return cards
})

// 按需加载的服务处于过渡态时定期刷新，全部恢复后停止轮询。
let healthPollTimer: ReturnType<typeof setInterval> | null = null
const HEALTH_POLL_INTERVAL_MS = 4000
const TRANSIENT_STATES = new Set(['ready', 'cold', 'degraded'])

function _hasTransientService(): boolean {
  const services = healthData.value.services || {}
  return Object.values(services).some((s: any) => TRANSIENT_STATES.has(s.status))
}

function _syncHealthPolling() {
  const hasTransient = _hasTransientService()
  if (hasTransient && healthPollTimer === null) {
    healthPollTimer = setInterval(loadHealth, HEALTH_POLL_INTERVAL_MS)
  } else if (!hasTransient && healthPollTimer !== null) {
    clearInterval(healthPollTimer)
    healthPollTimer = null
  }
}

const degradationModes = [
  { value: 'full', label: '正常', icon: '✅' },
  { value: 'cached', label: '仅缓存', icon: '💾' },
  { value: 'simplified', label: '简化', icon: '⚡' },
  { value: 'offline', label: '离线', icon: '📴' },
]

const overallHealth = computed(() => {
  const services = healthData.value.services || {}
  const statuses = Object.values(services).map((s: any) => s.status)
  if (statuses.includes('unhealthy')) return 'unhealthy'
  if (statuses.includes('degraded')) return 'degraded'
  return 'healthy'
})

onMounted(refreshAll)

onUnmounted(() => {
  if (healthPollTimer !== null) {
    clearInterval(healthPollTimer)
    healthPollTimer = null
  }
})

async function refreshAll() {
  await Promise.all([
    loadHealth(),
    loadCircuitBreakers(),
    loadAdminData('metrics', data => { metrics.value = data }),
    loadAdminData('degradation', data => { degradationMode.value = data.mode || 'full' }),
  ])
}

async function loadAdminData(endpoint: string, apply: (data: any) => void) {
  try {
    const response = await fetch(apiUrl('api/admin/' + endpoint))
    apply(await response.json())
  } catch (e) {
    console.error('Load ' + endpoint.replace('-', ' ') + ' error:', e)
  }
}

function loadHealth() {
  return loadAdminData('health', data => {
    healthData.value = data
    _syncHealthPolling()
  })
}

function loadCircuitBreakers() {
  return loadAdminData('circuit-breakers', data => { circuitBreakers.value = data })
}

async function resetCircuitBreaker(name: string | number) {
  if (await adminRequest(`api/admin/circuit-breakers/${name}/reset`)) {
    await loadCircuitBreakers()
  }
}

async function setDegradationMode(mode: string) {
  if (await adminRequest(`api/admin/degradation/mode/${mode}`)) {
    degradationMode.value = mode
  }
}

async function adminRequest(path: string): Promise<boolean> {
  if (adminBusy.value) return false
  adminBusy.value = true
  adminError.value = ''
  try {
    const response = await fetch(apiUrl(path), {
      method: 'POST',
      headers: adminKey.value ? { 'X-Admin-Key': adminKey.value } : {},
    })
    if (!response.ok) {
      adminError.value = response.status === 401 || response.status === 403
        ? '认证失败，请检查管理凭据。' : '操作未完成，请稍后重试。'
      return false
    }
    return true
  } catch (e) {
    adminError.value = '暂时无法连接服务，请稍后重试。'
    return false
  } finally {
    adminBusy.value = false
  }
}

function formatServiceName(name: string | number): string {
  const nameStr = String(name)
  const names: Record<string, string> = {
    llm: 'LLM 模型',
    milvus: 'Milvus 数据库',
    redis: 'Redis 缓存',
    embedding: '嵌入模型',
    reranker: '重排模型',
    retriever: '检索器',
  }
  return names[nameStr] || nameStr.toUpperCase()
}

function getStatusLabel(status: string): string {
  const labels: Record<string, string> = {
    healthy: '正常',
    degraded: '降级',
    unhealthy: '异常',
    ready: '就绪',
    cold: '未加载',
  }
  return labels[status] || status
}

function getStateLabel(state: string): string {
  const labels: Record<string, string> = {
    closed: '关闭',
    open: '打开',
    half_open: '半开',
  }
  return labels[state] || state
}

function getFailureRate(stats: any): string {
  const total = (stats.successful_calls || 0) + (stats.failed_calls || 0)
  if (total === 0) return '0'
  return ((stats.failed_calls || 0) / total * 100).toFixed(1)
}

function formatUptime(seconds: number): string {
  if (!seconds) return '0s'
  const hours = Math.floor(seconds / 3600)
  const minutes = Math.floor((seconds % 3600) / 60)
  if (hours > 0) return `${hours}h ${minutes}m`
  return `${minutes}m`
}
</script>

<style scoped>
.admin-view {
  --refresh-background: white;
  --refresh-hover: var(--neutral-50);
}

.credential-note { color: var(--neutral-500); font-size: 13px; }
.operation-error { color: var(--error-500); }
#admin-key { margin-left: var(--spacing-md); padding: var(--spacing-sm); max-width: 100%; }

.section {
  background: white;
  border-radius: var(--radius-xl);
  padding: var(--spacing-lg);
  margin-bottom: var(--spacing-lg);
  box-shadow: var(--shadow-sm);
}

.section-header {
  justify-content: space-between;
  margin-bottom: var(--spacing-md);
}

.section-header h2 {
  display: flex;
  align-items: center;
  gap: var(--spacing-sm);
  font-size: 16px;
  font-weight: 600;
  margin: 0;
}

.section-header h2 svg {
  color: var(--neutral-500);
}

.overall-status {
  padding: var(--spacing-xs) var(--spacing-md);
  border-radius: var(--radius-full);
  font-size: 13px;
  font-weight: 500;
}

.overall-status.healthy,
.health-card.healthy .health-icon,
.circuit-state.closed,
.metric-icon.uptime {
  background: var(--success-100);
  color: var(--success-500);
}

.overall-status.degraded,
.health-card.degraded .health-icon,
.circuit-state.half_open,
.metric-icon.gc {
  background: var(--warning-100);
  color: var(--warning-500);
}

.overall-status.unhealthy,
.health-card.unhealthy .health-icon,
.circuit-state.open {
  background: var(--error-100);
  color: var(--error-500);
}

.health-grid,
.metrics-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(200px, 1fr));
  gap: var(--spacing-md);
}

.metric-card,
.health-card {
  display: flex;
  gap: var(--spacing-md);
  padding: var(--spacing-md);
  background: var(--neutral-50);
  border-radius: var(--radius-lg);
}

.health-card {
  border-left: 4px solid var(--neutral-300);
}

.health-card.healthy {
  border-left-color: var(--success-500);
}

.health-card.degraded {
  border-left-color: var(--warning-500);
}

.health-card.unhealthy {
  border-left-color: var(--error-500);
}

/* 模型按需加载，ready 和 cold 用中性色显示。 */
.health-card.ready,
.health-card.cold {
  border-left-color: var(--neutral-400);
}

.health-card.ready .health-icon,
.health-card.cold .health-icon {
  background: var(--neutral-100);
  color: var(--neutral-500);
}

.health-icon {
  width: 40px;
  height: 40px;
  border-radius: var(--radius-md);
  flex-shrink: 0;
}

.service-name {
  font-weight: 600;
  font-size: 14px;
}

.service-status {
  font-size: 13px;
  color: var(--neutral-600);
  margin-top: 2px;
}

.service-circuit {
  font-size: 12px;
  color: var(--neutral-500);
  margin-top: 4px;
}

.circuit-list {
  gap: var(--spacing-sm);
}

.circuit-item {
  gap: var(--spacing-lg);
  padding: var(--spacing-md);
  background: var(--neutral-50);
  border-radius: var(--radius-md);
}

.circuit-info {
  gap: var(--spacing-sm);
  min-width: 180px;
}

.circuit-name {
  font-weight: 500;
}

.circuit-state {
  padding: 2px 8px;
  border-radius: var(--radius-full);
  font-size: 12px;
  font-weight: 500;
}

.circuit-stats {
  display: flex;
  gap: var(--spacing-lg);
  flex: 1;
}

.stat-item {
  align-items: center;
}

.stat-item .stat-label {
  font-size: 11px;
  color: var(--neutral-500);
}

.stat-item .stat-value {
  font-size: 16px;
  font-weight: 600;
}

.stat-item .stat-value.success {
  color: var(--success-500);
}

.stat-item .stat-value.error {
  color: var(--error-500);
}

.btn-reset {
  padding: var(--spacing-xs) var(--spacing-md);
  background: var(--primary-500);
  color: white;
  border-radius: var(--radius-md);
  font-weight: 500;
}

.btn-reset:hover:not(:disabled) {
  background: var(--primary-600);
}

.btn-reset:disabled {
  opacity: 0.5;
}

.degradation-control {
  gap: var(--spacing-md);
}

.mode-options {
  display: flex;
  gap: var(--spacing-sm);
  flex-wrap: wrap;
}

.mode-btn {
  align-items: center;
  gap: var(--spacing-xs);
  padding: var(--spacing-md) var(--spacing-lg);
  background: var(--neutral-50);
  border: 2px solid var(--neutral-200);
  border-radius: var(--radius-lg);
}

.mode-btn:hover {
  border-color: var(--primary-200);
  background: var(--primary-50);
}

.mode-btn.active {
  border-color: var(--primary-400);
  background: var(--primary-50);
}

.mode-icon {
  font-size: 24px;
}

.mode-label {
  font-size: 13px;
  font-weight: 500;
  color: var(--neutral-700);
}

.metric-icon {
  width: 48px;
  height: 48px;
  border-radius: var(--radius-md);
  flex-shrink: 0;
}

.metric-icon.memory {
  background: var(--primary-100);
  color: var(--primary-500);
}

.metric-icon.virtual {
  background: var(--info-100);
  color: var(--info-500);
}

.metric-info {
  justify-content: center;
}

.metric-value {
  font-size: 20px;
  font-weight: 700;
}

.metric-label {
  font-size: 12px;
  color: var(--neutral-500);
}

.no-data {
  text-align: center;
  padding: var(--spacing-xl);
  color: var(--neutral-500);
}

@media (max-width: 768px) {

  .health-grid,
  .metrics-grid {
    grid-template-columns: 1fr;
  }

  .circuit-item {
    flex-direction: column;
    align-items: flex-start;
  }

  .circuit-stats {
    width: 100%;
    justify-content: space-between;
  }

  .mode-options {
    flex-direction: column;
  }

  .mode-btn {
    flex-direction: row;
    width: 100%;
  }
}
</style>
