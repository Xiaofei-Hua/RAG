<template>
  <div class="app-container">
    <aside class="flex-column sidebar" :class="{ collapsed: sidebarCollapsed }">
      <div class="flex-row sidebar-header">
        <div class="flex-row logo" v-if="!sidebarCollapsed">
          <div class="flex-center logo-icon">
            <AppIcon stroke-linecap="round" stroke-linejoin="round" name="layers" :size="24" />
          </div>
          <div class="logo-text">
            <h1>RAG Platform</h1>
            <span class="logo-subtitle">Enterprise AI</span>
          </div>
        </div>
        <button class="flex-center sidebar-toggle" @click="sidebarCollapsed = !sidebarCollapsed">
          <AppIcon v-if="sidebarCollapsed" :size="20">
            <path d="M9 18l6-6-6-6"/>
          </AppIcon>
          <AppIcon v-else :size="20">
            <path d="M15 18l-6-6 6-6"/>
          </AppIcon>
        </button>
      </div>

      <nav class="flex-column nav-menu">
        <router-link
          v-for="page in pages" :key="page.name" :to="page.path"
          class="flex-row nav-item" :class="{ active: $route.path === page.path }"
          :data-testid="'nav-' + page.name"
        >
          <AppIcon class="nav-icon" :name="page.meta.icon" :size="20" />
          <span v-if="!sidebarCollapsed" class="nav-text">{{ page.meta.label }}</span>
        </router-link>
      </nav>

      <div class="sidebar-footer" v-if="!sidebarCollapsed">
        <div class="flex-row status-indicator">
          <span class="status-dot" :class="isHealthy ? 'healthy' : 'unhealthy'"></span>
          <span class="status-text">{{ isHealthy ? '系统正常' : '系统异常' }}</span>
        </div>
      </div>
    </aside>

    <main class="flex-column main-content">
      <router-view v-slot="{ Component }">
        <transition name="fade" mode="out-in">
          <component :is="Component" />
        </transition>
      </router-view>
    </main>

    <div class="flex-column toast-container">
      <TransitionGroup name="toast">
        <div v-for="toast in toasts" :key="toast.id" :class="['flex-row toast', toast.type]">
          <AppIcon v-if="toast.type === 'success'" name="success" :size="18" />
          <AppIcon v-else-if="toast.type === 'error'" name="error" :size="18" />
          <span>{{ toast.message }}</span>
        </div>
      </TransitionGroup>
    </div>
  </div>
</template>

<script setup lang="ts">
import AppIcon from '@/components/AppIcon.vue'
import { pages } from '@/router'
import { ref, onMounted } from 'vue'
import { useChatStore } from '@/stores/chat'
import { useToast } from '@/stores/toast'
import { apiUrl } from '@/utils/api'

const chatStore = useChatStore()
const { toasts } = useToast()
const sidebarCollapsed = ref(false)
const isHealthy = ref(true)

onMounted(async () => {
  chatStore.initSession()
  try {
    const response = await fetch(apiUrl('api/admin/health'))
    const data = await response.json()
    isHealthy.value = data.status === 'healthy'
  } catch {
    isHealthy.value = false
  }
})
</script>

<style scoped>
.app-container {
  display: flex;
  height: 100vh;
  overflow: hidden;
  background: var(--neutral-50);
}

.sidebar {
  width: 260px;
  background: linear-gradient(180deg, #1a1a2e 0%, #16213e 100%);
  color: white;
  transition: width var(--transition-normal);
  flex-shrink: 0;
}

.sidebar.collapsed {
  width: 72px;
}

.sidebar-header {
  justify-content: space-between;
  padding: var(--spacing-lg);
  border-bottom: 1px solid rgba(255, 255, 255, 0.1);
}

.logo {
  gap: var(--spacing-md);
}

.logo-icon {
  width: 40px;
  height: 40px;
  background: linear-gradient(135deg, var(--primary-400), var(--primary-600));
  border-radius: var(--radius-lg);
  color: white;
}

.logo-text h1 {
  font-size: 18px;
  font-weight: 700;
  margin: 0;
  background: linear-gradient(135deg, #fff, #a5b4fc);
  -webkit-background-clip: text;
  -webkit-text-fill-color: transparent;
  background-clip: text;
}

.logo-subtitle {
  font-size: 11px;
  color: var(--neutral-400);
  text-transform: uppercase;
  letter-spacing: 1px;
}

.sidebar-toggle {
  width: 32px;
  height: 32px;
  border-radius: var(--radius-md);
  background: rgba(255, 255, 255, 0.1);
  color: white;
  cursor: pointer;
  transition: background var(--transition-fast);
}

.sidebar-toggle:hover {
  background: rgba(255, 255, 255, 0.2);
}

.nav-menu {
  flex: 1;
  padding: var(--spacing-md);
  gap: var(--spacing-xs);
}

.nav-item {
  gap: var(--spacing-md);
  padding: var(--spacing-md);
  border-radius: var(--radius-md);
  color: var(--neutral-400);
  text-decoration: none;
  transition: all var(--transition-fast);
}

.nav-item:hover {
  background: rgba(255, 255, 255, 0.08);
  color: white;
}

.nav-item.active {
  background: linear-gradient(135deg, var(--primary-500), var(--primary-600));
  color: white;
  box-shadow: 0 4px 12px rgba(102, 126, 234, 0.4);
}

.nav-icon {
  flex-shrink: 0;
}

.nav-text {
  font-weight: 500;
  white-space: nowrap;
}

.sidebar-footer {
  padding: var(--spacing-lg);
  border-top: 1px solid rgba(255, 255, 255, 0.1);
}

.status-indicator {
  gap: var(--spacing-sm);
  font-size: 13px;
}

.status-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  animation: pulse 2s infinite;
}

.status-dot.healthy {
  background: var(--success-500);
  box-shadow: 0 0 8px var(--success-500);
}

.status-dot.unhealthy {
  background: var(--error-500);
  box-shadow: 0 0 8px var(--error-500);
}

.status-text {
  color: var(--neutral-400);
}

.main-content {
  flex: 1;
  overflow: auto;
}

@keyframes pulse {
  0%, 100% {
    opacity: 0.6;
  }
  50% {
    opacity: 1;
  }
}

@media (max-width: 768px) {
  .sidebar {
    position: fixed;
    left: 0;
    top: 0;
    bottom: 0;
    z-index: 100;
    transform: translateX(-100%);
  }

  .sidebar:not(.collapsed) {
    transform: translateX(0);
  }
}

.toast-container {
  position: fixed;
  top: 20px;
  right: 20px;
  z-index: 9999;
  gap: 8px;
}

.toast {
  gap: 8px;
  padding: 12px 20px;
  border-radius: 8px;
  font-size: 14px;
  font-weight: 500;
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.15);
  min-width: 240px;
  max-width: 400px;
}

.toast svg {
  flex-shrink: 0;
}

.toast.success {
  background: #ecfdf5;
  color: #065f46;
  border: 1px solid #a7f3d0;
}

.toast.error {
  background: #fef2f2;
  color: #991b1b;
  border: 1px solid #fecaca;
}

.toast.info {
  background: #eff6ff;
  color: #1e40af;
  border: 1px solid #bfdbfe;
}

.toast-enter-active { transition: all 0.3s ease; }
.toast-leave-active { transition: all 0.2s ease; }
.toast-enter-from { opacity: 0; transform: translateX(40px); }
.toast-leave-to { opacity: 0; transform: translateY(-10px); }
</style>
