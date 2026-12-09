import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { http } from '@/api/http'

import { P } from '@/constants/permissions'

import { useAuthStore, type Me } from '../auth'

const salesExecutive: Me = {
  id: 'u1',
  email: 'exec@example.com',
  first_name: 'Esha',
  last_name: 'Executive',
  full_name: 'Esha Executive',
  phone: null,
  is_super_admin: false,
  tenant: {
    id: 't1',
    name: 'Demo Builders',
    slug: 'demo-builders',
    timezone: 'Asia/Kolkata',
    currency: 'INR',
  },
  role: { id: 'r1', slug: 'sales_executive', name: 'Sales Executive' },
  permissions: [P.PROJECTS_READ, P.LEADS_CREATE, P.LEADS_READ, P.LEADS_EDIT],
}

describe('auth store', () => {
  beforeEach(() => setActivePinia(createPinia()))

  it('grants nothing when signed out', () => {
    const auth = useAuthStore()
    expect(auth.isAuthenticated).toBe(false)
    expect(auth.can(P.PROJECTS_READ)).toBe(false)
  })

  it('checks every permission passed to can()', () => {
    const auth = useAuthStore()
    auth.user = salesExecutive

    expect(auth.can(P.LEADS_READ)).toBe(true)
    expect(auth.can(P.LEADS_READ, P.LEADS_EDIT)).toBe(true)
    expect(auth.can(P.LEADS_READ, P.LEADS_ASSIGN)).toBe(false)
    expect(auth.can(P.PROJECTS_WRITE)).toBe(false)
  })

  it('does not call the server on load when there is no session cookie', async () => {
    const post = vi.spyOn(http, 'post')
    const auth = useAuthStore()

    await auth.restoreSession()

    expect(post).not.toHaveBeenCalled()
    expect(auth.isAuthenticated).toBe(false)
    post.mockRestore()
  })
})
