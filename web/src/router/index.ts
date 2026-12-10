import { createRouter, createWebHistory } from 'vue-router'
import ChatView from '@/views/ChatView.vue'

export const pages = [
  {
    path: '/',
    name: 'chat',
    meta: { label: '对话', icon: 'chat' },
    component: ChatView,
  },
  {
    path: '/documents',
    name: 'documents',
    meta: { label: '文档管理', icon: 'document-list' },
    component: () => import('@/views/DocumentsView.vue'),
  },
  {
    path: '/sessions',
    name: 'sessions',
    meta: { label: '会话历史', icon: 'clock' },
    component: () => import('@/views/SessionsView.vue'),
  },
  {
    path: '/admin',
    name: 'admin',
    meta: { label: '系统管理', icon: 'settings' },
    component: () => import('@/views/AdminView.vue'),
  },
]

export default createRouter({
  history: createWebHistory(import.meta.env.BASE_URL),
  routes: pages,
})
