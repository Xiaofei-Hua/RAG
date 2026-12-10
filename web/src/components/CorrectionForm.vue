<template>
  <form class="correction-box" data-testid="correction-box" @submit.prevent="submit">
    <h4>纠正回答</h4>
    <p class="scope-note">示例在当前领域跨会话使用；普通提交审核后生效。</p>
    <details><summary>原问题与回答</summary><p>{{ question }}</p><p class="original">{{ originalAnswer }}</p></details>
    <label>适用问题（多轮提问请补全型号和条件）
      <textarea v-model="matchQuestion" maxlength="2000" rows="2" required data-testid="correction-question" />
    </label>
    <label>完整正确答案
      <textarea v-model="answer" maxlength="6000" rows="5" required placeholder="请输入完整的正确回答内容..." data-testid="correction-input" />
    </label>
    <label>纠错原因（可选）<input v-model="reason" maxlength="1000" data-testid="correction-reason" /></label>
    <label>参考依据（可选）<input v-model="reference" maxlength="1000" data-testid="correction-reference" /></label>
    <label>适用版本（可选，填写后仅在问题明确包含该版本时匹配）<input v-model="version" maxlength="100" data-testid="correction-version" /></label>
    <label class="publish-option"><input v-model="publish" type="checkbox" data-testid="correction-publish" />我是管理员，立即发布</label>
    <input v-if="publish" v-model="adminKey" type="password" autocomplete="off" placeholder="管理凭据（仅本次使用）" data-testid="correction-admin-key" />
    <p v-if="error" role="alert" data-testid="correction-error">{{ error }}</p>
    <div class="correction-actions">
      <button type="submit" :disabled="busy || !answer.trim() || !matchQuestion.trim()" data-testid="correction-submit">{{ busy ? '正在保存…' : publish ? '保存并生效' : '提交审核' }}</button>
      <button type="button" :disabled="busy" data-testid="correction-cancel" @click="$emit('cancel')">取消</button>
    </div>
  </form>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import { apiUrl } from '../utils/api'

const props = defineProps<{ question: string; originalAnswer: string; sessionId: string; messageId: string; traceId: string }>()
const emit = defineEmits<{ saved: [record: { id: string; status: string }]; cancel: [] }>()
const matchQuestion = ref(props.question)
const answer = ref('')
const reason = ref('')
const reference = ref('')
const version = ref('')
const publish = ref(false)
const adminKey = ref('')
const busy = ref(false)
const error = ref('')

async function submit() {
  if (busy.value) return
  busy.value = true
  error.value = ''
  try {
    const response = await fetch(apiUrl(`api/feedback/corrections${publish.value ? '/publish' : ''}`), {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', ...(publish.value && adminKey.value ? { 'X-Admin-Key': adminKey.value } : {}) },
      body: JSON.stringify({ question: props.question, match_question: matchQuestion.value.trim(), original_answer: props.originalAnswer,
        corrected_answer: answer.value.trim(), reason: reason.value, reference: reference.value, version: version.value,
        session_id: props.sessionId, message_id: props.messageId, trace_id: props.traceId }),
    })
    if (!response.ok) {
      error.value = response.status === 401 || response.status === 403 ? '管理凭据无效，请检查后重试。'
        : response.status === 422 ? '请检查问题、答案长度和适用范围。' : '纠错未保存，请稍后重试。'
      return
    }
    const record = await response.json()
    adminKey.value = ''
    emit('saved', record)
  } catch {
    error.value = '无法连接服务，纠错未保存，请重试。'
  } finally {
    busy.value = false
  }
}
</script>

<style scoped>
.correction-box { margin-top: 12px; padding: 16px; border: 1px solid var(--primary-200); border-radius: 10px; background: var(--primary-50); }
h4 { margin: 0 0 8px; }
label { display: block; margin-top: 10px; font-size: 13px; }
input:not([type=checkbox]), textarea { display: block; width: 100%; box-sizing: border-box; margin-top: 5px; padding: 8px; border: 1px solid var(--neutral-300); border-radius: 6px; font: inherit; background: white; }
textarea { resize: vertical; }
.scope-note, details { font-size: 12px; color: var(--neutral-600); }
.original { max-height: 140px; overflow: auto; white-space: pre-wrap; }
.publish-option { display: flex; align-items: center; gap: 6px; }
[role=alert] { color: var(--error-500); }
.correction-actions { display: flex; gap: 8px; justify-content: flex-end; margin-top: 12px; }
button { padding: 7px 14px; border: 1px solid var(--primary-200); border-radius: 6px; background: white; cursor: pointer; }
button[type=submit] { background: var(--primary-600); color: white; }
button:disabled { opacity: .5; cursor: default; }
</style>
