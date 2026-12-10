<template>
  <section class="section corrections" data-testid="admin-section-corrections">
    <h2>纠错示例</h2>
    <p>管理当前领域的人工问答示例。审核发布后用于后续回答，停用立即影响新请求。</p>
    <form class="filters" @submit.prevent="load(0)">
      <input v-model="search" placeholder="搜索问题或答案" maxlength="200" data-testid="corrections-search" />
      <select v-model="status" data-testid="corrections-filter"><option value="">全部状态</option><option value="pending">待审核</option><option value="active">已生效</option><option value="disabled">已停用</option></select>
      <button :disabled="busy" data-testid="corrections-refresh">查询 / 刷新</button>
    </form>
    <p v-if="error" role="alert" data-testid="corrections-error">{{ error }}</p>
    <p v-if="!rows.length && !error">暂无纠错示例</p>
    <article v-for="row in rows" :key="row.id" data-testid="correction-record">
      <div class="record-heading"><strong>{{ row.match_question }}</strong><span>{{ labels[row.status] }} · 修订 {{ row.revision }}</span></div>
      <p class="answer">{{ row.corrected_answer }}</p>
      <small>{{ row.version ? `版本：${row.version} · ` : '' }}{{ row.scope === 'none' ? '当前领域' : row.scope }}</small>
      <div class="actions">
        <button v-if="row.status !== 'active'" :disabled="busy" data-testid="correction-approve" @click="update(row, { status: 'active' })">审核生效</button>
        <button v-if="row.status !== 'disabled'" :disabled="busy" data-testid="correction-disable" @click="update(row, { status: 'disabled' })">停用</button>
        <button :disabled="busy" data-testid="correction-edit" @click="editing = { ...row }">修改</button>
        <button :disabled="busy" data-testid="correction-history" @click="history(row)">修订记录</button>
      </div>
      <form v-if="editing?.id === row.id" class="editor" @submit.prevent="save(row)">
        <label>适用问题<input v-model="editing.match_question" maxlength="2000" required data-testid="correction-edit-question" /></label>
        <label>正确答案<textarea v-model="editing.corrected_answer" maxlength="6000" rows="4" required data-testid="correction-edit-answer" /></label>
        <label>适用版本<input v-model="editing.version" maxlength="100" /></label>
        <label>原因<input v-model="editing.reason" maxlength="1000" /></label>
        <label>依据<input v-model="editing.reference" maxlength="1000" /></label>
        <button :disabled="busy" data-testid="correction-edit-save">保存修订</button><button type="button" @click="editing = null">取消</button>
      </form>
      <details v-if="histories[row.id]" open data-testid="correction-revisions"><summary>修订记录</summary><p v-for="item in histories[row.id]" :key="item.revision">修订 {{ item.revision }} · {{ labels[item.status] }}：{{ item.corrected_answer }}</p></details>
    </article>
    <div class="pagination"><button :disabled="busy || offset === 0" @click="load(offset - 20)">上一页</button><span>共 {{ total }} 条</span><button :disabled="busy || offset + 20 >= total" @click="load(offset + 20)">下一页</button></div>
  </section>
</template>

<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { apiUrl } from '../utils/api'

interface Correction { id: string; status: string; revision: number; match_question: string; corrected_answer: string; version: string; reason: string; reference: string; scope: string }
const props = defineProps<{ adminKey: string }>()
const labels: Record<string, string> = { pending: '待审核', active: '已生效', disabled: '已停用' }
const rows = ref<Correction[]>([])
const histories = ref<Record<string, Correction[]>>({})
const editing = ref<Correction | null>(null)
const search = ref(''), status = ref(''), error = ref('')
const busy = ref(false), offset = ref(0), total = ref(0)
const headers = () => ({ 'Content-Type': 'application/json', ...(props.adminKey ? { 'X-Admin-Key': props.adminKey } : {}) })

async function request(path: string, options: RequestInit = {}) {
  const response = await fetch(apiUrl(`api/feedback/corrections${path}`), { ...options, headers: headers() })
  if (!response.ok) throw new Error(response.status === 401 || response.status === 403 ? '请填写有效管理凭据后刷新。' : response.status === 409 ? '该示例已被修改，请刷新后重试。' : '操作未完成，请稍后重试。')
  return response.json()
}
async function load(start = 0) {
  if (busy.value) return
  busy.value = true; error.value = ''
  try {
    const params = new URLSearchParams({ search: search.value, status: status.value, limit: '20', offset: String(start) })
    const data = await request(`?${params}`)
    rows.value = data.items; total.value = data.total; offset.value = start
  } catch (e) { error.value = e instanceof Error ? e.message : '连接失败，请重试。' }
  finally { busy.value = false }
}
async function update(row: Correction, changes: Partial<Correction>) {
  if (busy.value) return
  busy.value = true; error.value = ''
  try {
    await request(`/${row.id}`, { method: 'PATCH', body: JSON.stringify({ expected_revision: row.revision, ...changes }) })
    editing.value = null; delete histories.value[row.id]
  } catch (e) { error.value = e instanceof Error ? e.message : '连接失败，请重试。'; return }
  finally { busy.value = false }
  await load(offset.value)
}
async function save(row: Correction) {
  if (!editing.value) return
  const { match_question, corrected_answer, version, reason, reference } = editing.value
  await update({ ...row, revision: editing.value.revision }, { match_question, corrected_answer, version, reason, reference })
}
async function history(row: Correction) {
  error.value = ''
  try { histories.value[row.id] = (await request(`/${row.id}/history`)).history }
  catch (e) { error.value = e instanceof Error ? e.message : '连接失败，请重试。' }
}
onMounted(() => load())
</script>

<style scoped>
.corrections { background: white; padding: 20px; border-radius: 12px; margin-bottom: 24px; }
h2 { margin: 0 0 8px; font-size: 17px; }
.corrections > p, small { color: var(--neutral-500); font-size: 13px; }
.filters, .actions, .pagination { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
article { padding: 16px 0; border-top: 1px solid var(--neutral-200); }
.record-heading { display: flex; justify-content: space-between; gap: 12px; overflow-wrap: anywhere; }
.record-heading span { font-size: 12px; white-space: nowrap; color: var(--primary-600); }
.answer { white-space: pre-wrap; overflow-wrap: anywhere; }
.actions { margin-top: 10px; }
input, select, textarea, button { border: 1px solid var(--neutral-300); border-radius: 6px; padding: 8px; font: inherit; font-size: 13px; background: white; }
button { cursor: pointer; color: var(--primary-600); }
button:disabled { opacity: .5; cursor: default; }
.editor { display: grid; gap: 8px; padding: 12px; margin-top: 10px; background: var(--neutral-50); }
label input, textarea { display: block; width: 100%; box-sizing: border-box; }
[role=alert] { color: var(--error-500); }
details { margin-top: 12px; font-size: 13px; }
.pagination { margin-top: 12px; justify-content: flex-end; font-size: 13px; }
</style>
