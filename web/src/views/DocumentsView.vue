<template>
  <div class="management-view documents-view">
    <PageHeader title="文档管理" description="上传和管理知识库文档，支持 Markdown、文本和 PDF 格式">
      <div class="header-stats">
        <div class="stat-item">
          <span class="stat-value">{{ documents.length }}</span>
          <span class="stat-label">文档总数</span>
        </div>
        <div class="stat-item">
          <span class="stat-value">{{ totalChunks }}</span>
          <span class="stat-label">分块数量</span>
        </div>
      </div>
    </PageHeader>

    <label v-if="deleteNeedsKey" class="delete-auth">
      删除文档需要管理员密钥
      <input v-model="deleteAdminKey" type="password" autocomplete="off" data-testid="document-admin-key" placeholder="输入后重新点击删除" />
    </label>

    <div
      class="upload-area"
      :class="{ dragging: isDragging }"
      @drop.prevent="handleDrop"
      @dragover.prevent="isDragging = true"
      @dragleave.prevent="isDragging = false"
      data-testid="upload-area"
    >
      <input
        type="file"
        ref="fileInput"
        @change="handleFileSelect"
        accept=".md,.txt,.pdf"
        hidden
        multiple
        data-testid="file-input"
      />
      <div class="upload-content" @click="fileInput?.click()">
        <div class="flex-center upload-icon">
          <AppIcon stroke-width="1.5" :size="32">
            <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/>
            <polyline points="17 8 12 3 7 8"/>
            <line x1="12" y1="3" x2="12" y2="15"/>
          </AppIcon>
        </div>
        <h3>拖拽文件到此处上传</h3>
        <p>或点击选择文件</p>
        <div class="upload-formats">
          <span class="format-badge">.md</span>
          <span class="format-badge">.txt</span>
          <span class="format-badge">.pdf</span>
        </div>
      </div>
    </div>

    <div v-if="uploading" class="flex-row upload-progress">
      <div class="progress-bar">
        <div class="progress-fill" :style="{ width: uploadProgress + '%' }"></div>
      </div>
      <span class="progress-text">正在上传 ({{ uploadCurrent }}/{{ uploadTotal }})... {{ uploadProgress }}%</span>
    </div>

    <div class="document-section">
      <div class="flex-row section-header">
        <h2>已上传文档</h2>
        <div class="section-actions">
          <div class="flex-row search-box">
            <AppIcon :size="18">
              <circle cx="11" cy="11" r="8"/>
              <path d="M21 21l-4.35-4.35"/>
            </AppIcon>
            <input type="text" v-model="searchQuery" placeholder="搜索文档..." data-testid="doc-search" />
          </div>
        </div>
      </div>

      <EmptyState
        v-if="filteredDocuments.length === 0"
        data-testid="doc-empty"
        icon="file" title="暂无文档"
        description="上传文档以开始构建知识库"
      />

      <div v-else class="record-grid document-grid" data-testid="doc-grid">
        <div v-for="doc in filteredDocuments" :key="doc.id" class="record-card document-card" data-testid="doc-card">
          <div class="doc-header">
            <div class="flex-center doc-icon" :class="getFileType(doc.filename)">
              <AppIcon name="file" :size="20" />
            </div>
            <div class="doc-actions">
              <button class="flex-center btn-icon-sm delete" @click="deleteDocument(doc.id)" title="删除" data-testid="doc-delete">
                <AppIcon name="trash" :size="16" />
              </button>
            </div>
          </div>
          <div class="doc-body">
            <h4 class="doc-name">{{ doc.filename }}</h4>
            <div class="doc-meta">
              <span class="flex-row meta-item">
                <AppIcon :size="12">
                  <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/>
                  <polyline points="7 10 12 15 17 10"/>
                  <line x1="12" y1="15" x2="12" y2="3"/>
                </AppIcon>
                {{ formatSize(doc.size_bytes) }}
              </span>
              <span class="flex-row meta-item">
                <AppIcon :size="12">
                  <rect x="3" y="3" width="7" height="7"/>
                  <rect x="14" y="3" width="7" height="7"/>
                  <rect x="14" y="14" width="7" height="7"/>
                  <rect x="3" y="14" width="7" height="7"/>
                </AppIcon>
                {{ doc.chunks || 0 }} 分块
              </span>
            </div>
          </div>
          <div class="record-footer doc-footer">
            <span class="status-badge" :class="doc.status">{{ getStatusText(doc.status) }}</span>
            <span class="upload-time">{{ formatDate(doc.created_at) }}</span>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import EmptyState from '@/components/EmptyState.vue'
import PageHeader from '@/components/PageHeader.vue'
import AppIcon from '@/components/AppIcon.vue'
import { ref, computed, onMounted } from 'vue'
import { useToast } from '@/stores/toast'
import { useUploadStore } from '@/stores/upload'
import { apiUrl } from '@/utils/api'
import { formatDate } from '@/utils/date'

interface DocumentInfo {
  id: string
  filename: string
  status: string
  chunks: number
  created_at: number
  size_bytes: number
  file_hash: string
}

const toast = useToast()
const uploadStore = useUploadStore()
const documents = ref<DocumentInfo[]>([])
const fileInput = ref<HTMLInputElement | null>(null)
const isDragging = ref(false)
const uploading = ref(false)
const uploadProgress = ref(0)
const uploadTotal = ref(0)
const uploadCurrent = ref(0)
const searchQuery = ref('')
const deleteNeedsKey = ref(false)
const deleteAdminKey = ref('')

const totalChunks = computed(() => {
  return documents.value.reduce((sum, doc) => sum + (doc.chunks || 0), 0)
})

const filteredDocuments = computed(() => {
  if (!searchQuery.value) return documents.value
  const query = searchQuery.value.toLowerCase()
  return documents.value.filter(doc =>
    doc.filename?.toLowerCase().includes(query)
  )
})

onMounted(loadDocuments)

async function loadDocuments() {
  try {
    const response = await fetch(apiUrl('api/documents'))
    const data = await response.json()
    documents.value = data.documents || []
  } catch (e) {
    console.error('Load documents error:', e)
  }
}

async function handleFileSelect(event: Event) {
  const files = (event.target as HTMLInputElement).files
  if (files?.length) await uploadFiles(Array.from(files))
}

async function handleDrop(event: DragEvent) {
  isDragging.value = false
  const files = event.dataTransfer?.files
  if (files) {
    await uploadFiles(Array.from(files))
  }
}

async function uploadFiles(files: File[]) {
  uploading.value = true
  uploadStore.setUploading(true)
  uploadTotal.value = files.length
  uploadCurrent.value = 0
  uploadProgress.value = 0

  const failedFiles: string[] = []

  for (const file of files) {
    uploadCurrent.value++
    const ok = await uploadSingleFile(file)
    if (!ok) failedFiles.push(file.name)
  }

  uploading.value = false
  uploadStore.setUploading(false)
  uploadProgress.value = 0

  if (failedFiles.length === 0) {
    toast.show(`${files.length > 1 ? files.length + ' 个文件' : files[0].name} 上传成功，正在建立索引...`, 'success', 4000)
  } else if (failedFiles.length < files.length) {
    toast.show(`${files.length - failedFiles.length} 个上传成功，${failedFiles.length} 个失败`, 'info', 4000)
  }
}

async function uploadSingleFile(file: File): Promise<boolean> {
  try {
    const formData = new FormData()
    formData.append('file', file)

    const xhr = new XMLHttpRequest()
    xhr.timeout = 120000
    xhr.upload.addEventListener('progress', (e) => {
      if (e.lengthComputable) {
        const fileProgress = Math.round((e.loaded / e.total) * 100)
        uploadProgress.value = Math.round(((uploadCurrent.value - 1) / uploadTotal.value) * 100 + fileProgress / uploadTotal.value)
      }
    })

    const promise = new Promise((resolve, reject) => {
      xhr.onload = () => {
        if (xhr.status >= 200 && xhr.status < 300) {
          resolve(xhr.response)
        } else {
          let message = `上传失败 (${xhr.status || '网络错误'})`
          try {
            const resp = JSON.parse(xhr.responseText)
            message = resp.detail || resp.error?.message || message
          } catch {
            const text = xhr.responseText?.trim()
            if (text) message = text.slice(0, 200)
          }
          reject(new Error(message))
        }
      }
      xhr.onerror = () => reject(new Error('上传失败：无法连接到后端或代理'))
      xhr.ontimeout = () => reject(new Error('上传超时：请检查后端是否仍在处理或代理超时配置'))
    })

    xhr.open('POST', apiUrl('api/documents/upload'))
    xhr.send(formData)

    await promise
    await loadDocuments()
    return true
  } catch (e: any) {
    console.error('Upload error:', e)
    toast.show(e.message || `上传 ${file.name} 失败`, 'error')
    return false
  }
}

async function deleteDocument(docId: string) {
  if (!confirm('确定删除此文档？此操作不可撤销。')) return

  try {
    const resp = await fetch(apiUrl(`api/documents/${encodeURIComponent(docId)}`), {
      method: 'DELETE',
      headers: deleteAdminKey.value ? { 'X-Admin-Key': deleteAdminKey.value } : {},
    })
    if (resp.ok) {
      toast.show('文档删除成功', 'success')
    } else if (resp.status === 401 || resp.status === 403) {
      deleteNeedsKey.value = true
      toast.show('请输入有效的管理员密钥后重试删除', 'error')
    } else {
      toast.show('删除失败', 'error')
    }
    await loadDocuments()
  } catch (e) {
    console.error('Delete error:', e)
    toast.show('删除失败', 'error')
  }
}

function formatSize(bytes: number): string {
  if (!bytes) return '0 B'
  const units = ['B', 'KB', 'MB', 'GB']
  const i = Math.floor(Math.log(bytes) / Math.log(1024))
  return (bytes / Math.pow(1024, i)).toFixed(1) + ' ' + units[i]
}

function getFileType(filename: string): string {
  const ext = filename?.split('.').pop()?.toLowerCase() || ''
  if (ext === 'md') return 'markdown'
  if (ext === 'pdf') return 'pdf'
  return 'text'
}

function getStatusText(status: string): string {
  const statusMap: Record<string, string> = {
    processing: '处理中',
    indexed: '已索引',
    failed: '处理失败',
    pending: '处理中',
    processed: '已处理',
    error: '处理失败',
  }
  return statusMap[status] || status || '已上传'
}
</script>

<style scoped>
.delete-auth { display: flex; flex-wrap: wrap; gap: 10px; align-items: center; margin: 16px 0; font-size: 14px; }
.delete-auth input { padding: 8px; border: 1px solid var(--border-color); border-radius: 6px; }

.header-stats {
  display: flex;
  gap: var(--spacing-lg);
}

.stat-item {
  text-align: center;
  padding: var(--spacing-md) var(--spacing-lg);
  background: white;
  border-radius: var(--radius-lg);
  box-shadow: var(--shadow-sm);
}

.stat-value {
  display: block;
  font-size: 24px;
  font-weight: 700;
  color: var(--primary-500);
}

.stat-label {
  font-size: 12px;
  color: var(--neutral-500);
}

.upload-area {
  border: 2px dashed var(--neutral-300);
  border-radius: var(--radius-xl);
  padding: var(--spacing-2xl);
  text-align: center;
  cursor: pointer;
  transition: all var(--transition-normal);
  background: white;
  margin-bottom: var(--spacing-xl);
}

.upload-area:hover,
.upload-area.dragging {
  border-color: var(--primary-400);
  background: var(--primary-50);
}

.upload-icon {
  width: 64px;
  height: 64px;
  margin: 0 auto var(--spacing-md);
  background: var(--primary-100);
  border-radius: var(--radius-lg);
}

.upload-icon svg {
  color: var(--primary-500);
}

.upload-content h3 {
  font-size: 18px;
  font-weight: 600;
  margin: 0 0 var(--spacing-xs) 0;
}

.upload-content p {
  color: var(--neutral-500);
  margin: 0 0 var(--spacing-md) 0;
}

.upload-formats {
  display: flex;
  gap: var(--spacing-sm);
  justify-content: center;
}

.format-badge {
  padding: var(--spacing-xs) var(--spacing-sm);
  background: var(--neutral-100);
  border-radius: var(--radius-sm);
  font-size: 12px;
  font-family: var(--font-mono);
  color: var(--neutral-600);
}

.upload-progress {
  gap: var(--spacing-md);
  padding: var(--spacing-md);
  background: var(--primary-50);
  border-radius: var(--radius-md);
  margin-bottom: var(--spacing-lg);
}

.progress-bar {
  flex: 1;
  height: 4px;
  background: var(--neutral-200);
  border-radius: var(--radius-full);
  overflow: hidden;
}

.progress-fill {
  height: 100%;
  background: linear-gradient(90deg, var(--primary-400), var(--primary-500));
  transition: width var(--transition-fast);
}

.progress-text {
  font-size: 13px;
  color: var(--primary-600);
  font-weight: 500;
}

.document-section {
  background: white;
  border-radius: var(--radius-xl);
  padding: var(--spacing-lg);
  box-shadow: var(--shadow-sm);
}

.section-header {
  justify-content: space-between;
  margin-bottom: var(--spacing-lg);
}

.section-header h2 {
  font-size: 18px;
  font-weight: 600;
  margin: 0;
}

.search-box {
  gap: var(--spacing-sm);
  padding: var(--spacing-sm) var(--spacing-md);
  background: var(--neutral-50);
  border: 1px solid var(--neutral-200);
  border-radius: var(--radius-md);
}

.search-box svg {
  color: var(--neutral-400);
}

.search-box input {
  border: none;
  background: transparent;
  padding: 0;
  font-size: 14px;
  width: 200px;
}

.search-box input:focus {
  outline: none;
}

.document-grid {
  --record-min-width: 280px;
}

.document-card {
  background: var(--neutral-50);
}

.document-card:hover {
  border-color: var(--primary-200);
}

.doc-header {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  margin-bottom: var(--spacing-sm);
}

.doc-icon {
  width: 40px;
  height: 40px;
  border-radius: var(--radius-md);
}

.doc-icon.markdown {
  background: var(--primary-100);
  color: var(--primary-600);
}

.doc-icon.pdf {
  background: var(--error-100);
  color: var(--error-500);
}

.doc-icon.text {
  background: var(--neutral-200);
  color: var(--neutral-600);
}

.doc-actions {
  display: flex;
  gap: var(--spacing-xs);
}

.btn-icon-sm {
  width: 28px;
  height: 28px;
  border-radius: var(--radius-sm);
  color: var(--neutral-500);
}

.btn-icon-sm:hover {
  background: var(--neutral-200);
  color: var(--neutral-700);
}

.btn-icon-sm.delete:hover {
  background: var(--error-100);
  color: var(--error-500);
}

.doc-body {
  margin-bottom: var(--spacing-sm);
}

.doc-name {
  font-size: 14px;
  font-weight: 600;
  margin: 0 0 var(--spacing-xs) 0;
  word-break: break-word;
}

.doc-meta {
  display: flex;
  gap: var(--spacing-md);
}

.meta-item {
  gap: var(--spacing-xs);
  font-size: 12px;
  color: var(--neutral-500);
}

.status-badge {
  font-size: 11px;
  padding: 2px 8px;
  border-radius: var(--radius-full);
  font-weight: 500;
}

.status-badge.processed {
  background: var(--success-100);
  color: var(--success-500);
}

.status-badge.pending {
  background: var(--warning-100);
  color: var(--warning-500);
}

.status-badge.error {
  background: var(--error-100);
  color: var(--error-500);
}

.upload-time {
  font-size: 11px;
  color: var(--neutral-400);
}

@media (max-width: 768px) {

  .header-stats {
    width: 100%;
  }

  .stat-item {
    flex: 1;
  }

}
</style>
