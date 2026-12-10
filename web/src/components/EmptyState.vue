<template>
  <div class="empty-state">
    <div class="flex-center empty-icon">
      <AppIcon :name="icon" :size="40" stroke-width="1.5" />
    </div>
    <h3>{{ title }}</h3>
    <p>{{ description }}</p>
    <slot />
  </div>
</template>

<script setup lang="ts">
import AppIcon from './AppIcon.vue'

defineProps<{ title: string; description: string; icon: string }>()
</script>

<style scoped>
.empty-state {
  text-align: center;
  padding: var(--spacing-2xl);
}

.empty-icon {
  width: 80px;
  height: 80px;
  margin: 0 auto var(--spacing-md);
  background: var(--empty-icon-background, var(--neutral-100));
  border-radius: var(--radius-lg);
}

.empty-icon svg {
  color: var(--neutral-400);
}

h3 {
  font-size: 18px;
  font-weight: 600;
  margin: 0 0 var(--spacing-xs);
}

p {
  color: var(--neutral-500);
  margin: 0 0 var(--empty-description-margin, 0px);
}
</style>
