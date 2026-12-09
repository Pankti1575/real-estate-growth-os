/**
 * Routes. Each module's screens are lazy-loaded (`() => import(...)`) so the first page loads fast.
 *
 * meta.public      - reachable without signing in
 * meta.permission  - required permission; users without it are sent to the dashboard
 * meta.title       - browser tab title
 */
import { createRouter, createWebHistory } from 'vue-router'

import { P, type Permission } from '@/constants/permissions'
import AppLayout from '@/layouts/AppLayout.vue'
import { useAuthStore } from '@/stores/auth'

declare module 'vue-router' {
  interface RouteMeta {
    public?: boolean
    permission?: Permission
    title?: string
  }
}

const router = createRouter({
  history: createWebHistory(import.meta.env.BASE_URL),
  routes: [
    {
      path: '/login',
      name: 'login',
      component: () => import('@/modules/auth/LoginView.vue'),
      meta: { public: true, title: 'Sign in' },
    },
    {
      path: '/',
      component: AppLayout,
      children: [
        {
          path: '',
          name: 'dashboard',
          component: () => import('@/modules/dashboard/DashboardView.vue'),
          meta: { title: 'Dashboard' },
        },
        {
          path: 'projects',
          name: 'projects',
          component: () => import('@/modules/projects/ProjectListView.vue'),
          meta: { permission: P.PROJECTS_READ, title: 'Projects' },
        },
        {
          path: 'projects/:id',
          name: 'project-detail',
          component: () => import('@/modules/projects/ProjectDetailView.vue'),
          props: true,
          meta: { permission: P.PROJECTS_READ, title: 'Project' },
        },
      ],
    },
    {
      path: '/:pathMatch(.*)*',
      name: 'not-found',
      component: () => import('@/modules/system/NotFoundView.vue'),
      meta: { public: true, title: 'Not found' },
    },
  ],
})

router.beforeEach(async (to) => {
  const auth = useAuthStore()
  await auth.restoreSession()

  if (to.meta.public) {
    return to.name === 'login' && auth.isAuthenticated ? { name: 'dashboard' } : true
  }
  if (!auth.isAuthenticated) {
    return { name: 'login', query: { redirect: to.fullPath } }
  }
  if (to.meta.permission && !auth.can(to.meta.permission)) {
    return { name: 'dashboard', query: { denied: to.path } }
  }
  return true
})

router.afterEach((to) => {
  document.title = to.meta.title ? `${to.meta.title} · Growth OS` : 'Growth OS'
})

export default router
