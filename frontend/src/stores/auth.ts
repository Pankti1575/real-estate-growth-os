/**
 * Who is signed in and what they may do.
 *
 * The access token lives only in memory (http.ts). On page reload it is gone, so
 * `restoreSession()` asks /auth/refresh - the httpOnly cookie proves who we are.
 */
import { defineStore } from 'pinia'
import { computed, ref } from 'vue'

import { http, readCookie, registerRefresher, setAccessToken } from '@/api/http'
import type { Permission } from '@/constants/permissions'

export interface Me {
  id: string
  email: string
  first_name: string
  last_name: string
  full_name: string
  phone: string | null
  is_super_admin: boolean
  tenant: { id: string; name: string; slug: string; timezone: string; currency: string } | null
  role: { id: string; slug: string; name: string } | null
  permissions: string[]
}

interface TokenResponse {
  access_token: string
  token_type: string
  expires_in: number
  user: Me
}

export const useAuthStore = defineStore('auth', () => {
  const user = ref<Me | null>(null)
  const sessionChecked = ref(false)

  const isAuthenticated = computed(() => user.value !== null)
  const granted = computed(() => new Set(user.value?.permissions ?? []))

  /** True only if the user has every permission listed. */
  function can(...permissions: Permission[]): boolean {
    return permissions.every((p) => granted.value.has(p))
  }

  function applyTokens(data: TokenResponse): void {
    setAccessToken(data.access_token)
    user.value = data.user
  }

  function clear(): void {
    setAccessToken(null)
    user.value = null
  }

  /** `rememberMe` keeps the session for 30 days instead of 12 hours (SRS FR-001). */
  async function login(email: string, password: string, rememberMe = false): Promise<void> {
    const { data } = await http.post<TokenResponse>('/auth/login', {
      email,
      password,
      remember_me: rememberMe,
    })
    applyTokens(data)
  }

  async function refresh(): Promise<string | null> {
    try {
      const { data } = await http.post<TokenResponse>('/auth/refresh')
      applyTokens(data)
      return data.access_token
    } catch {
      clear()
      return null
    }
  }

  /** Called once by the router before the first navigation. */
  async function restoreSession(): Promise<void> {
    if (sessionChecked.value) return
    // The readable csrf_token cookie lives exactly as long as the refresh cookie:
    // no csrf_token means no session to restore, so skip a request that would fail.
    if (readCookie('csrf_token')) await refresh()
    sessionChecked.value = true
  }

  async function logout(): Promise<void> {
    try {
      await http.post('/auth/logout')
    } finally {
      clear()
    }
  }

  registerRefresher(refresh)

  return { user, isAuthenticated, can, login, logout, refresh, restoreSession }
})
