<script setup lang="ts">
/**
 * Create or edit a project. Pass `project` to edit; leave it null to create.
 * Client-side checks mirror the backend's so users see errors before submitting;
 * server errors (409 duplicate code, 400 field errors) are shown under the right input too.
 */
import AutoComplete from 'primevue/autocomplete'
import Button from 'primevue/button'
import DatePicker from 'primevue/datepicker'
import Dialog from 'primevue/dialog'
import InputText from 'primevue/inputtext'
import Message from 'primevue/message'
import Select from 'primevue/select'
import Textarea from 'primevue/textarea'
import { useToast } from 'primevue/usetoast'
import { computed, reactive, ref, watch } from 'vue'

import { ApiError, errorMessage } from '@/api/http'

import { createProject, updateProject } from './api'
import {
  PROJECT_STATUS_OPTIONS,
  PROJECT_TYPE_OPTIONS,
  type Project,
  type ProjectInput,
} from './types'

const props = defineProps<{ project: Project | null }>()
const visible = defineModel<boolean>('visible', { required: true })
const emit = defineEmits<{ saved: [project: Project] }>()

const toast = useToast()
const saving = ref(false)
const formError = ref<string | null>(null)
const serverFieldErrors = ref<Record<string, string>>({})
const submitted = ref(false)

type FormState = Omit<ProjectInput, 'launch_date' | 'possession_date'> & {
  launch_date: Date | null
  possession_date: Date | null
}

const toDate = (value: string | null) => (value ? new Date(`${value}T00:00:00`) : null)
const toIsoDate = (value: Date | null) =>
  value
    ? `${value.getFullYear()}-${String(value.getMonth() + 1).padStart(2, '0')}-${String(value.getDate()).padStart(2, '0')}`
    : null

/** Form values for a new project (p = null) or a copy of an existing one. */
function toForm(p: Project | null): FormState {
  return {
    name: p?.name ?? '',
    code: p?.code ?? '',
    project_type: p?.project_type ?? 'RESIDENTIAL',
    status: p?.status ?? 'UPCOMING',
    rera_number: p?.rera_number ?? '',
    description: p?.description ?? null,
    address_line: p?.address_line ?? null,
    city: p?.city ?? '',
    state: p?.state ?? 'Gujarat',
    pincode: p?.pincode ?? null,
    latitude: p?.latitude ?? null,
    longitude: p?.longitude ?? null,
    total_land_area_acres: p?.total_land_area_acres ?? null,
    amenities: [...(p?.amenities ?? [])],
    launch_date: toDate(p?.launch_date ?? null),
    possession_date: toDate(p?.possession_date ?? null),
  }
}

const form = reactive<FormState>(toForm(null))
const isEdit = computed(() => props.project !== null)

watch(visible, (open) => {
  if (!open) return
  Object.assign(form, toForm(props.project))
  submitted.value = false
  formError.value = null
  serverFieldErrors.value = {}
})

const clientErrors = computed<Record<string, string>>(() => {
  const errors: Record<string, string> = {}
  if (form.name.trim().length < 3) errors.name = 'Name needs at least 3 characters'
  // SRS FR-013: RERA registration is mandatory for every project
  if (!/^[A-Za-z0-9][A-Za-z0-9/\-. ]{4,59}$/.test(form.rera_number.trim()))
    errors.rera_number = 'Enter the RERA registration number, e.g. PR/GJ/AHMEDABAD/AUDA/RAA01234'
  if (!/^[A-Za-z0-9-]{2,30}$/.test(form.code.trim()))
    errors.code = '2–30 letters, digits or dashes, e.g. SH-01'
  if (form.city.trim().length < 2) errors.city = 'Enter the city'
  if (form.state.trim().length < 2) errors.state = 'Enter the state'
  if (form.pincode && !/^\d{6}$/.test(form.pincode)) errors.pincode = 'Pincode has 6 digits'
  if (form.launch_date && form.possession_date && form.possession_date < form.launch_date)
    errors.possession_date = 'Possession cannot be before launch'
  return errors
})

function fieldError(field: string): string | null {
  if (serverFieldErrors.value[field]) return serverFieldErrors.value[field] ?? null
  return submitted.value ? (clientErrors.value[field] ?? null) : null
}

async function save(): Promise<void> {
  submitted.value = true
  serverFieldErrors.value = {}
  formError.value = null
  if (Object.keys(clientErrors.value).length > 0) return

  const payload: ProjectInput = {
    ...form,
    code: form.code.trim().toUpperCase(),
    rera_number: form.rera_number.trim().toUpperCase(),
    pincode: form.pincode || null,
    total_land_area_acres: form.total_land_area_acres || null,
    launch_date: toIsoDate(form.launch_date),
    possession_date: toIsoDate(form.possession_date),
  }

  saving.value = true
  try {
    const saved = props.project
      ? await updateProject(props.project.id, payload)
      : await createProject(payload)
    toast.add({
      severity: 'success',
      summary: isEdit.value ? 'Project updated' : 'Project created',
      detail: saved.name,
      life: 3000,
    })
    emit('saved', saved)
    visible.value = false
  } catch (error) {
    if (error instanceof ApiError && error.status === 409) {
      serverFieldErrors.value = { code: error.message }
    } else if (error instanceof ApiError && error.code === 'validation_error') {
      serverFieldErrors.value = error.fieldErrors()
      formError.value = 'Please fix the highlighted fields.'
    } else {
      formError.value = errorMessage(error)
    }
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <Dialog
    v-model:visible="visible"
    modal
    :header="isEdit ? 'Edit project' : 'New project'"
    :style="{ width: '44rem' }"
    :breakpoints="{ '720px': '95vw' }"
    :closable="!saving"
  >
    <form id="project-form" novalidate @submit.prevent="save">
      <Message v-if="formError" severity="error" class="form-message">{{ formError }}</Message>
      <div class="form-grid">
        <div class="field">
          <label for="p-name">Project name</label>
          <InputText id="p-name" v-model="form.name" :invalid="!!fieldError('name')" />
          <small v-if="fieldError('name')" class="error">{{ fieldError('name') }}</small>
        </div>
        <div class="field">
          <label for="p-code">Code</label>
          <InputText id="p-code" v-model="form.code" :invalid="!!fieldError('code')" />
          <small v-if="fieldError('code')" class="error">{{ fieldError('code') }}</small>
          <small v-else class="hint">Short and unique, used in unit numbers</small>
        </div>
        <div class="field">
          <label for="p-type">Type</label>
          <Select
            v-model="form.project_type"
            input-id="p-type"
            :options="PROJECT_TYPE_OPTIONS"
            option-label="label"
            option-value="value"
          />
        </div>
        <div class="field">
          <label for="p-status">Status</label>
          <Select
            v-model="form.status"
            input-id="p-status"
            :options="PROJECT_STATUS_OPTIONS"
            option-label="label"
            option-value="value"
          />
        </div>
        <div class="field span-2">
          <label for="p-rera">RERA registration number</label>
          <InputText
            id="p-rera"
            v-model="form.rera_number"
            class="mono"
            :invalid="!!fieldError('rera_number')"
          />
          <small v-if="fieldError('rera_number')" class="error">{{
            fieldError('rera_number')
          }}</small>
        </div>
        <div class="field span-2">
          <label for="p-address">Address</label>
          <InputText id="p-address" v-model="form.address_line" />
        </div>
        <div class="field">
          <label for="p-city">City</label>
          <InputText id="p-city" v-model="form.city" :invalid="!!fieldError('city')" />
          <small v-if="fieldError('city')" class="error">{{ fieldError('city') }}</small>
        </div>
        <div class="field">
          <label for="p-state">State</label>
          <InputText id="p-state" v-model="form.state" :invalid="!!fieldError('state')" />
          <small v-if="fieldError('state')" class="error">{{ fieldError('state') }}</small>
        </div>
        <div class="field">
          <label for="p-pincode">Pincode</label>
          <InputText
            id="p-pincode"
            v-model="form.pincode"
            inputmode="numeric"
            maxlength="6"
            :invalid="!!fieldError('pincode')"
          />
          <small v-if="fieldError('pincode')" class="error">{{ fieldError('pincode') }}</small>
        </div>
        <div class="field" />
        <div class="field">
          <label for="p-land-area">Total Land Area (Acres)</label>
           <InputText
             id="p-land-area"
             v-model="form.total_land_area_acres"
             inputmode="decimal"
             placeholder="e.g. 2.50"
          />
        </div>
        <div class="field">
          <label for="p-launch">Launch date</label>
          <DatePicker
            v-model="form.launch_date"
            input-id="p-launch"
            date-format="dd M yy"
            show-icon
          />
        </div>
        <div class="field">
          <label for="p-possession">Possession date</label>
          <DatePicker
            v-model="form.possession_date"
            input-id="p-possession"
            date-format="dd M yy"
            show-icon
            :invalid="!!fieldError('possession_date')"
          />
          <small v-if="fieldError('possession_date')" class="error">
            {{ fieldError('possession_date') }}
          </small>
        </div>
        <div class="field span-2">
          <label for="p-amenities">Amenities</label>
          <!-- typeahead off + multiple = free-text chips; Enter adds a chip instead of submitting -->
          <AutoComplete
            v-model="form.amenities"
            input-id="p-amenities"
            multiple
            fluid
            :typeahead="false"
          />
          <small class="hint">Type an amenity and press Enter</small>
        </div>
        <div class="field span-2">
          <label for="p-description">Description</label>
          <Textarea id="p-description" v-model="form.description" rows="3" auto-resize />
        </div>
      </div>
    </form>
    <template #footer>
      <Button
        label="Cancel"
        severity="secondary"
        text
        :disabled="saving"
        @click="visible = false"
      />
      <Button
        type="submit"
        form="project-form"
        :label="isEdit ? 'Save changes' : 'Create project'"
        :loading="saving"
      />
    </template>
  </Dialog>
</template>

<style scoped>
.form-message {
  margin-bottom: var(--space-4);
}
</style>
