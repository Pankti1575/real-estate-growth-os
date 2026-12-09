/**
 * Loading / error / data state for one API call - so every screen handles all its states
 * the same way.
 *
 *   const { data, loading, error, run } = useRequest(() => listProjects(query.value))
 *   onMounted(run)
 *   // template: loading -> skeleton, error -> <ErrorState :message="error" @retry="run" />,
 *   //           empty   -> <EmptyState>, otherwise the content
 */
import { ref, shallowRef, type Ref, type ShallowRef } from 'vue'

import { errorMessage } from '@/api/http'

export interface RequestState<T> {
  data: ShallowRef<T | null>
  loading: Ref<boolean>
  error: Ref<string | null>
  run: () => Promise<void>
}

export function useRequest<T>(fn: () => Promise<T>): RequestState<T> {
  const data = shallowRef<T | null>(null)
  const loading = ref(false)
  const error = ref<string | null>(null)
  let latest = 0

  async function run(): Promise<void> {
    const callId = ++latest
    loading.value = true
    error.value = null
    try {
      const result = await fn()
      if (callId === latest) data.value = result // ignore answers to superseded calls
    } catch (err) {
      if (callId === latest) error.value = errorMessage(err)
    } finally {
      if (callId === latest) loading.value = false
    }
  }

  return { data, loading, error, run }
}
