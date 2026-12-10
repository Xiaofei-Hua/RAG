<template>
  <div class="page-header">
    <div class="header-content">
      <h1>{{ title }}</h1>
      <p>{{ description }}</p>
    </div>
    <slot />
  </div>
</template>

<script setup lang="ts">
defineProps<{ title: string; description: string }>()
</script>

<style scoped>
.page-header {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  margin-bottom: var(--spacing-xl);
}

h1 {
  font-size: 28px;
  font-weight: 700;
  margin: 0 0 var(--spacing-xs);
}

p {
  color: var(--neutral-500);
  margin: 0;
}

@media (max-width: 768px) {
  .page-header {
    flex-direction: column;
    gap: var(--spacing-md);
  }
}
</style>
