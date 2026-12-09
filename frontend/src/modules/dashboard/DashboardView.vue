<script setup lang="ts">
/**
 * Starting dashboard. T-32/T-33 replace the stat row with the real owner dashboard
 * (leads, follow-ups, visits, bookings) once those modules exist.
 */
import Button from 'primevue/button'
import Message from 'primevue/message'
import Skeleton from 'primevue/skeleton'
import { computed, onMounted } from 'vue'
import { useRoute } from 'vue-router'

import ErrorState from '@/components/ErrorState.vue'
import PageHeader from '@/components/PageHeader.vue'
import { useRequest } from '@/composables/useRequest'
import { P } from '@/constants/permissions'
import { listProjects } from '@/modules/projects/api'
import { useAuthStore } from '@/stores/auth'

const auth = useAuthStore()
const route = useRoute()

const canSeeProjects = computed(() => auth.can(P.PROJECTS_READ))
const deniedPath = computed(() =>
  typeof route.query.denied === 'string' ? route.query.denied : null,
)
const firstName = computed(() => auth.user?.first_name ?? '')

const { data, loading, error, run } = useRequest(async () => {
  const [active, ready] = await Promise.all([
    listProjects({ size: 1 }),
    listProjects({ size: 1, status: 'READY_TO_MOVE' }),
  ])
  return { active: active.total, ready: ready.total }
})

onMounted(() => {
  if (canSeeProjects.value) run()
})
</script>

<template>
  <PageHeader
    :title="`Welcome, ${firstName}`"
    :subtitle="auth.user?.tenant?.name ?? 'Platform administration'"
  />

  <Message v-if="deniedPath" severity="warn" class="block">
    You don't have access to <span class="mono">{{ deniedPath }}</span>. Ask your company owner if
    you need it.
  </Message>

  <div v-if="auth.user?.is_super_admin" class="card">
    <h2 class="label">Super Admin</h2>
    <p>
      Builder companies are onboarded through the platform API:
      <span class="mono">POST /api/v1/platform/tenants</span>. Open the API docs, press
      <strong>Authorize</strong>, and sign in with this account.
    </p>
    <a href="/docs" target="_blank" rel="noopener">
      <Button label="Open API docs" icon="pi pi-external-link" severity="secondary" outlined />
    </a>
  </div>

  <template v-else-if="canSeeProjects">
    <ErrorState v-if="error" :message="error" @retry="run" />
    <div v-else class="stats">
      <RouterLink :to="{ name: 'projects' }" class="card stat">
        <span class="label">Active projects</span>
        <Skeleton v-if="loading || !data" width="3rem" height="2rem" />
        <span v-else class="stat__value">{{ data.active }}</span>
      </RouterLink>
      <RouterLink :to="{ name: 'projects', query: { status: 'READY_TO_MOVE' } }" class="card stat">
        <span class="label">Ready to move</span>
        <Skeleton v-if="loading || !data" width="3rem" height="2rem" />
        <span v-else class="stat__value">{{ data.ready }}</span>
      </RouterLink>
    </div>
  </template>
</template>

<style scoped>
.block {
  margin-bottom: var(--space-4);
}
.stats {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(200px, 1fr));
  gap: var(--space-4);
}
.stat {
  display: flex;
  flex-direction: column;
  gap: var(--space-2);
  color: inherit;
  text-decoration: none;
}
.stat:hover {
  border-color: var(--color-brand-500);
}
.stat__value {
  font-size: 1.75rem;
  font-weight: 700;
}
</style>
