<script setup lang="ts">
/**
 * REFERENCE SCREEN for a list page: server-side pagination and filters, plus all five states
 * (loading skeleton, error with retry, empty with action, filtered-empty, data).
 */
import Button from 'primevue/button'
import Column from 'primevue/column'
import DataTable, { type DataTablePageEvent } from 'primevue/datatable'
import IconField from 'primevue/iconfield'
import InputIcon from 'primevue/inputicon'
import InputText from 'primevue/inputtext'
import Select from 'primevue/select'
import Skeleton from 'primevue/skeleton'
import Tag from 'primevue/tag'
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import EmptyState from '@/components/EmptyState.vue'
import ErrorState from '@/components/ErrorState.vue'
import PageHeader from '@/components/PageHeader.vue'
import { useRequest } from '@/composables/useRequest'
import { P } from '@/constants/permissions'
import { useAuthStore } from '@/stores/auth'
import { formatDate, humanize } from '@/utils/format'

import { listProjects } from './api'
import ProjectFormDialog from './ProjectFormDialog.vue'
import {
  PROJECT_STATUS_OPTIONS,
  PROJECT_TYPE_OPTIONS,
  STATUS_SEVERITY,
  type Project,
  type ProjectQuery,
} from './types'

const auth = useAuthStore()
const router = useRouter()
const route = useRoute()

// Links such as /projects?status=READY_TO_MOVE open with that filter applied.
const statusFromUrl = PROJECT_STATUS_OPTIONS.find((o) => o.value === route.query.status)?.value
const query = reactive<ProjectQuery>({ page: 1, size: 20, status: statusFromUrl })
const search = ref('')
const { data, loading, error, run } = useRequest(() => listProjects({ ...query }))

const hasFilters = computed(() => Boolean(query.search || query.project_type || query.status))
const firstLoad = computed(() => loading.value && data.value === null)
const dialogOpen = ref(false)

// Debounce typing so we query once the user pauses, not on every key.
let searchTimer: ReturnType<typeof setTimeout> | undefined
watch(search, (value) => {
  clearTimeout(searchTimer)
  searchTimer = setTimeout(() => {
    query.search = value.trim() || undefined
    query.page = 1
  }, 300)
})
watch(
  () => [query.search, query.project_type, query.status, query.page, query.size],
  () => run(),
)
onMounted(run)

function onPage(event: DataTablePageEvent): void {
  query.page = event.page + 1
  query.size = event.rows
}

function clearFilters(): void {
  search.value = ''
  Object.assign(query, { search: undefined, project_type: undefined, status: undefined, page: 1 })
}

function openProject(project: Project): void {
  router.push({ name: 'project-detail', params: { id: project.id } })
}
</script>

<template>
  <PageHeader title="Projects" subtitle="Developments, their location and RERA details">
    <template #actions>
      <Button
        v-if="auth.can(P.PROJECTS_WRITE)"
        label="New project"
        icon="pi pi-plus"
        @click="dialogOpen = true"
      />
    </template>
  </PageHeader>

  <div class="toolbar">
    <IconField>
      <InputIcon class="pi pi-search" />
      <InputText
        v-model="search"
        placeholder="Search name, code or RERA"
        aria-label="Search projects"
      />
    </IconField>
    <Select
      v-model="query.project_type"
      :options="PROJECT_TYPE_OPTIONS"
      option-label="label"
      option-value="value"
      placeholder="All types"
      show-clear
      aria-label="Filter by type"
      @change="query.page = 1"
    />
    <Select
      v-model="query.status"
      :options="PROJECT_STATUS_OPTIONS"
      option-label="label"
      option-value="value"
      placeholder="All statuses"
      show-clear
      aria-label="Filter by status"
      @change="query.page = 1"
    />
  </div>

  <ErrorState v-if="error" :message="error" @retry="run" />

  <div v-else-if="firstLoad" class="card" aria-busy="true">
    <Skeleton v-for="n in 6" :key="n" height="2.25rem" class="skeleton-row" />
  </div>

  <div v-else-if="data && data.total === 0" class="card">
    <EmptyState
      v-if="hasFilters"
      icon="pi pi-filter-slash"
      title="No projects match these filters"
      description="Try a different search or clear the filters."
    >
      <Button label="Clear filters" severity="secondary" outlined @click="clearFilters" />
    </EmptyState>
    <EmptyState
      v-else
      icon="pi pi-building"
      title="No projects yet"
      description="Add your first project. Towers, units and leads all hang off a project."
    >
      <Button
        v-if="auth.can(P.PROJECTS_WRITE)"
        label="New project"
        icon="pi pi-plus"
        @click="dialogOpen = true"
      />
    </EmptyState>
  </div>

  <div v-else-if="data" class="card card--flush">
    <DataTable
      :value="data.items"
      lazy
      paginator
      :rows="query.size"
      :first="((query.page ?? 1) - 1) * (query.size ?? 20)"
      :total-records="data.total"
      :rows-per-page-options="[20, 50, 100]"
      :loading="loading"
      data-key="id"
      scrollable
      row-hover
      class="clickable-rows"
      @page="onPage"
      @row-click="openProject($event.data)"
    >
      <Column header="Project">
        <template #body="{ data: row }">
          <div class="project-name">{{ row.name }}</div>
          <div class="mono muted">{{ row.code }}</div>
        </template>
      </Column>
      <Column header="Type">
        <template #body="{ data: row }">{{ humanize(row.project_type) }}</template>
      </Column>
      <Column header="Status">
        <template #body="{ data: row }">
          <Tag
            :value="humanize(row.status)"
            :severity="STATUS_SEVERITY[row.status as Project['status']]"
          />
        </template>
      </Column>
      <Column field="city" header="City" />
      <Column header="RERA">
        <template #body="{ data: row }">
          <span class="mono">{{ row.rera_number }}</span>
        </template>
      </Column>
      <Column header="Possession">
        <template #body="{ data: row }">{{ formatDate(row.possession_date) }}</template>
      </Column>
    </DataTable>
  </div>

  <ProjectFormDialog v-model:visible="dialogOpen" :project="null" @saved="openProject" />
</template>

<style scoped>
.card--flush {
  padding: 0;
  overflow: hidden;
}
.skeleton-row + .skeleton-row {
  margin-top: var(--space-3);
}
.project-name {
  font-weight: 600;
}
.clickable-rows :deep(tbody tr) {
  cursor: pointer;
}
</style>
