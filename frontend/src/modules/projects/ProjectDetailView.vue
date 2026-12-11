<script setup lang="ts">
/**
 * One project. Sprint 1 (T-11) adds an "Inventory" tab next to "Overview" for towers and units.
 */
import Button from 'primevue/button'
import Skeleton from 'primevue/skeleton'
import Tab from 'primevue/tab'
import TabList from 'primevue/tablist'
import TabPanel from 'primevue/tabpanel'
import TabPanels from 'primevue/tabpanels'
import Tabs from 'primevue/tabs'
import Tag from 'primevue/tag'
import { useConfirm } from 'primevue/useconfirm'
import { useToast } from 'primevue/usetoast'
import { onMounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'

import { ApiError, errorMessage } from '@/api/http'
import EmptyState from '@/components/EmptyState.vue'
import ErrorState from '@/components/ErrorState.vue'
import PageHeader from '@/components/PageHeader.vue'
import { useRequest } from '@/composables/useRequest'
import { P } from '@/constants/permissions'
import { useAuthStore } from '@/stores/auth'
import { formatDate, formatDateTime, humanize } from '@/utils/format'

import { archiveProject, getProject } from './api'
import ProjectFormDialog from './ProjectFormDialog.vue'
import { STATUS_SEVERITY, type Project } from './types'

const props = defineProps<{ id: string }>()

const auth = useAuthStore()
const router = useRouter()
const confirm = useConfirm()
const toast = useToast()
const editOpen = ref(false)
const notFound = ref(false)

const {
  data: project,
  loading,
  error,
  run,
} = useRequest(async () => {
  notFound.value = false
  try {
    return await getProject(props.id)
  } catch (err) {
    if (err instanceof ApiError && err.status === 404) notFound.value = true
    throw err
  }
})
onMounted(run)
watch(() => props.id, run)

function onSaved(updated: Project): void {
  project.value = updated
}

function confirmArchive(target: Project): void {
  confirm.require({
    header: 'Archive this project?',
    message: `"${target.name}" will be hidden from lists. Its leads and bookings stay intact.`,
    icon: 'pi pi-exclamation-triangle',
    acceptProps: { label: 'Archive', severity: 'danger' },
    rejectProps: { label: 'Cancel', severity: 'secondary', text: true },
    accept: async () => {
      try {
        await archiveProject(target.id)
        toast.add({ severity: 'success', summary: 'Project archived', life: 3000 })
        await router.push({ name: 'projects' })
      } catch (err) {
        toast.add({ severity: 'error', summary: 'Could not archive', detail: errorMessage(err) })
      }
    },
  })
}
</script>

<template>
  <div v-if="loading && !project" aria-busy="true">
    <Skeleton width="40%" height="2rem" class="gap" />
    <Skeleton height="12rem" />
  </div>

  <div v-else-if="notFound" class="card">
    <EmptyState
      icon="pi pi-building"
      title="Project not found"
      description="It may have been removed, or the link is wrong."
    >
      <RouterLink :to="{ name: 'projects' }">
        <Button label="Back to projects" icon="pi pi-arrow-left" severity="secondary" outlined />
      </RouterLink>
    </EmptyState>
  </div>

  <ErrorState v-else-if="error" :message="error" @retry="run" />

  <template v-else-if="project">
    <PageHeader
      :title="project.name"
      :subtitle="`${humanize(project.project_type)} · ${project.city}, ${project.state}`"
    >
      <template #before-title>
        <RouterLink :to="{ name: 'projects' }" class="back-link">
          <i class="pi pi-arrow-left" aria-hidden="true" /> Projects
        </RouterLink>
      </template>
      <template #actions>
        <Tag v-if="project.is_archived" value="Archived" severity="secondary" />
        <Tag v-else :value="humanize(project.status)" :severity="STATUS_SEVERITY[project.status]" />
        <Button
          v-if="auth.can(P.PROJECTS_WRITE)"
          label="Edit"
          icon="pi pi-pencil"
          severity="secondary"
          outlined
          @click="editOpen = true"
        />
        <Button
          v-if="auth.can(P.PROJECTS_DELETE) && !project.is_archived"
          label="Archive"
          icon="pi pi-box"
          severity="danger"
          text
          @click="confirmArchive(project)"
        />
      </template>
    </PageHeader>

    <Tabs value="overview">
      <TabList>
        <Tab value="overview">Overview</Tab>
      </TabList>
      <TabPanels>
        <TabPanel value="overview">
          <div class="details">
            <section class="card">
              <h2 class="label">Registration</h2>
              <dl>
                <dt>Code</dt>
                <dd class="mono">{{ project.code }}</dd>
                <dt>RERA number</dt>
                <dd class="mono">{{ project.rera_number }}</dd>
                <dt>Total Land Area</dt>
                <dd>
                  {{
                    project.total_land_area_acres != null
                      ? `${project.total_land_area_acres} Acres`
                      : '—'
                  }}
                </dd>
                <dt>Launch</dt>
                <dd>{{ formatDate(project.launch_date) }}</dd>
                <dt>Possession</dt>
                <dd>{{ formatDate(project.possession_date) }}</dd>
              </dl>
            </section>
            <section class="card">
              <h2 class="label">Location</h2>
              <dl>
                <dt>Address</dt>
                <dd>{{ project.address_line ?? '—' }}</dd>
                <dt>City</dt>
                <dd>{{ project.city }}, {{ project.state }} {{ project.pincode ?? '' }}</dd>
                <dt>Last updated</dt>
                <dd>{{ formatDateTime(project.updated_at) }}</dd>
              </dl>
            </section>
            <section class="card span-2">
              <h2 class="label">Amenities</h2>
              <div v-if="project.amenities.length" class="chips">
                <Tag v-for="a in project.amenities" :key="a" :value="a" severity="secondary" />
              </div>
              <p v-else class="muted">No amenities listed.</p>
              <h2 class="label description-label">Description</h2>
              <p class="description">{{ project.description || 'No description yet.' }}</p>
            </section>
          </div>
        </TabPanel>
      </TabPanels>
    </Tabs>

    <ProjectFormDialog v-model:visible="editOpen" :project="project" @saved="onSaved" />
  </template>
</template>

<style scoped>
.gap {
  margin-bottom: var(--space-4);
}
:deep(.p-tabs),
:deep(.p-tablist-tab-list),
:deep(.p-tabpanels) {
  background: transparent;
}
:deep(.p-tabpanels) {
  padding: var(--space-4) 0 0;
}
.back-link {
  display: inline-flex;
  align-items: center;
  gap: var(--space-1);
  font-size: 0.8rem;
  text-decoration: none;
  margin-bottom: var(--space-2);
}
.details {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: var(--space-4);
}
.span-2 {
  grid-column: span 2;
}
h2.label {
  margin: 0 0 var(--space-3);
}
dl {
  display: grid;
  grid-template-columns: 9rem 1fr;
  gap: var(--space-2) var(--space-4);
  margin: 0;
}
dt {
  color: var(--color-muted);
}
dd {
  margin: 0;
}
.chips {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-2);
}
.description-label {
  margin-top: var(--space-5) !important;
}
.description {
  margin: 0;
  white-space: pre-line;
}
@media (max-width: 900px) {
  .details {
    grid-template-columns: 1fr;
  }
  .span-2 {
    grid-column: span 1;
  }
}
</style>
