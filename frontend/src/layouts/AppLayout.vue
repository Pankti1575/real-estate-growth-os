<script setup lang="ts">
import Button from 'primevue/button'
import { computed, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import { useAuthStore } from '@/stores/auth'

import { NAV_ITEMS, type NavItem } from './navigation'

const auth = useAuthStore()
const route = useRoute()
const router = useRouter()
const sidebarOpen = ref(false)

const visibleItems = computed(() =>
  NAV_ITEMS.filter((item) => !item.permission || auth.can(item.permission)),
)
const initials = computed(() =>
  (auth.user?.full_name ?? '?')
    .split(' ')
    .map((part) => part.charAt(0))
    .slice(0, 2)
    .join('')
    .toUpperCase(),
)

// Session ended elsewhere (token revoked, user deactivated): go to sign-in.
watch(
  () => auth.isAuthenticated,
  (signedIn) => {
    if (!signedIn) router.replace({ name: 'login', query: { redirect: route.fullPath } })
  },
)
watch(
  () => route.fullPath,
  () => (sidebarOpen.value = false),
)

/** "/" matches only itself; "/projects" also matches "/projects/<id>". */
function isActive(item: NavItem): boolean {
  const target = router.resolve(item.to).path
  if (target === '/') return route.path === '/'
  return route.path === target || route.path.startsWith(`${target}/`)
}

async function signOut(): Promise<void> {
  await auth.logout()
}
</script>

<template>
  <div class="shell" :class="{ 'shell--nav-open': sidebarOpen }">
    <aside class="sidebar" aria-label="Main navigation">
      <div class="sidebar__brand">
        <span class="sidebar__logo" aria-hidden="true">G</span>
        <div>
          <div class="sidebar__product">Growth OS</div>
          <div class="sidebar__tenant">{{ auth.user?.tenant?.name ?? 'Platform admin' }}</div>
        </div>
      </div>
      <nav class="sidebar__nav">
        <RouterLink
          v-for="item in visibleItems"
          :key="item.to.name"
          :to="item.to"
          class="sidebar__link"
          :class="{ 'sidebar__link--active': isActive(item) }"
          :aria-current="isActive(item) ? 'page' : undefined"
        >
          <i :class="item.icon" aria-hidden="true" />
          <span>{{ item.label }}</span>
        </RouterLink>
      </nav>
    </aside>

    <div class="shell__backdrop" aria-hidden="true" @click="sidebarOpen = false" />

    <div class="shell__main">
      <header class="topbar">
        <Button
          class="topbar__menu"
          icon="pi pi-bars"
          text
          severity="secondary"
          aria-label="Open menu"
          @click="sidebarOpen = true"
        />
        <div class="topbar__spacer" />
        <div class="topbar__user">
          <span class="topbar__avatar" aria-hidden="true">{{ initials }}</span>
          <div class="topbar__who">
            <div class="topbar__name">{{ auth.user?.full_name }}</div>
            <div class="topbar__role">{{ auth.user?.role?.name ?? 'Super Admin' }}</div>
          </div>
          <Button
            v-tooltip.bottom="'Sign out'"
            icon="pi pi-sign-out"
            text
            severity="secondary"
            aria-label="Sign out"
            @click="signOut"
          />
        </div>
      </header>
      <main class="content">
        <RouterView />
      </main>
    </div>
  </div>
</template>

<style scoped>
.shell {
  display: flex;
  min-height: 100vh;
}
.sidebar {
  width: var(--sidebar-width);
  flex-shrink: 0;
  background: var(--color-nav);
  color: var(--color-nav-text);
  display: flex;
  flex-direction: column;
}
.sidebar__brand {
  display: flex;
  align-items: center;
  gap: var(--space-3);
  height: var(--topbar-height);
  padding: 0 var(--space-4);
  border-bottom: 1px solid var(--color-nav-border);
}
.sidebar__logo {
  display: grid;
  place-items: center;
  width: 30px;
  height: 30px;
  border-radius: var(--radius-sm);
  background: var(--color-brand-600);
  color: #fff;
  font-weight: 700;
}
.sidebar__product {
  font-weight: 600;
  color: #fff;
  font-size: 0.9rem;
}
.sidebar__tenant {
  font-size: 0.75rem;
  color: var(--color-nav-muted);
  max-width: 150px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.sidebar__nav {
  display: flex;
  flex-direction: column;
  gap: 2px;
  padding: var(--space-3) var(--space-2);
}
.sidebar__link {
  display: flex;
  align-items: center;
  gap: var(--space-3);
  padding: var(--space-2) var(--space-3);
  border-radius: var(--radius-sm);
  color: var(--color-nav-text);
  font-size: 0.875rem;
  text-decoration: none;
}
.sidebar__link:hover {
  background: var(--color-nav-hover);
  color: #fff;
}
.sidebar__link:focus-visible {
  outline: 2px solid var(--color-brand-500);
  outline-offset: 1px;
}
.sidebar__link--active {
  background: var(--color-nav-hover);
  color: #fff;
  box-shadow: inset 3px 0 0 var(--color-brand-500);
}
.shell__main {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
}
.topbar {
  height: var(--topbar-height);
  display: flex;
  align-items: center;
  padding: 0 var(--space-4);
  background: var(--color-surface);
  border-bottom: 1px solid var(--color-border);
}
.topbar__spacer {
  flex: 1;
}
.topbar__menu {
  display: none;
}
.topbar__user {
  display: flex;
  align-items: center;
  gap: var(--space-3);
}
.topbar__avatar {
  display: grid;
  place-items: center;
  width: 32px;
  height: 32px;
  border-radius: 50%;
  background: var(--color-brand-50);
  color: var(--color-brand-700);
  font-size: 0.75rem;
  font-weight: 700;
}
.topbar__name {
  font-size: 0.85rem;
  font-weight: 600;
}
.topbar__role {
  font-size: 0.75rem;
  color: var(--color-muted);
}
.content {
  padding: var(--space-6);
  max-width: 1400px;
  width: 100%;
}
.shell__backdrop {
  display: none;
}

@media (max-width: 900px) {
  .sidebar {
    position: fixed;
    inset: 0 auto 0 0;
    z-index: 30;
    transform: translateX(-100%);
    transition: transform 0.2s ease;
  }
  .shell--nav-open .sidebar {
    transform: none;
  }
  .shell--nav-open .shell__backdrop {
    display: block;
    position: fixed;
    inset: 0;
    z-index: 20;
    background: rgb(15 23 42 / 0.4);
  }
  .topbar__menu {
    display: inline-flex;
  }
  .topbar__who {
    display: none;
  }
  .content {
    padding: var(--space-4);
  }
}
</style>
