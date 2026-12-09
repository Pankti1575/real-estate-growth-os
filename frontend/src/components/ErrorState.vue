<script setup lang="ts">
import Button from 'primevue/button'
import Message from 'primevue/message'

defineProps<{ message: string }>()
defineEmits<{ retry: [] }>()
</script>

<template>
  <Message severity="error" class="error-state">
    <div class="error-state__body">
      <span>{{ message }}</span>
      <Button
        label="Try again"
        icon="pi pi-refresh"
        size="small"
        outlined
        @click="$emit('retry')"
      />
    </div>
  </Message>
</template>

<style scoped>
.error-state__body {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--space-4);
  width: 100%;
}
</style>
