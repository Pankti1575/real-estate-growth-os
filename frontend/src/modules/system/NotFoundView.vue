<script setup lang="ts">
import Button from 'primevue/button'

import EmptyState from '@/components/EmptyState.vue'
</script>

<template>
  <div class="not-found">
    <EmptyState
      icon="pi pi-map"
      title="Page not found"
      description="The link may be old or mistyped. Head back to the dashboard."
    >
      <RouterLink :to="{ name: 'dashboard' }">
        <Button label="Go to dashboard" icon="pi pi-arrow-left" />
      </RouterLink>
    </EmptyState>
  </div>
</template>

<style scoped>
.not-found {
  min-height: 100vh;
  display: grid;
  place-items: center;
}
</style>
