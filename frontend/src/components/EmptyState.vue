<script setup lang="ts">
withDefaults(defineProps<{ icon?: string; title: string; description?: string }>(), {
  icon: 'pi pi-inbox',
  description: undefined,
})
</script>

<template>
  <div class="empty" role="status">
    <i :class="[icon, 'empty__icon']" aria-hidden="true" />
    <h2 class="empty__title">{{ title }}</h2>
    <p v-if="description" class="empty__description">{{ description }}</p>
    <div class="empty__action"><slot /></div>
  </div>
</template>

<style scoped>
.empty {
  display: flex;
  flex-direction: column;
  align-items: center;
  text-align: center;
  padding: var(--space-10) var(--space-4);
}
.empty__icon {
  font-size: 1.75rem;
  color: var(--color-brand-600);
  background: var(--color-brand-50);
  border-radius: 50%;
  padding: var(--space-4);
}
.empty__title {
  margin: var(--space-4) 0 var(--space-1);
  font-size: 1rem;
  font-weight: 600;
}
.empty__description {
  margin: 0;
  max-width: 420px;
  color: var(--color-muted);
}
.empty__action {
  margin-top: var(--space-4);
}
</style>
