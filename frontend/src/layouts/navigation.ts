/**
 * Sidebar menu. Add one entry per new screen; it shows only to users with `permission`.
 * Icons: https://primevue.org/icons
 */
import { P, type Permission } from '@/constants/permissions'

export interface NavItem {
  label: string
  icon: string
  to: { name: string }
  permission?: Permission
}

export const NAV_ITEMS: NavItem[] = [
  { label: 'Dashboard', icon: 'pi pi-chart-bar', to: { name: 'dashboard' } },
  {
    label: 'Projects',
    icon: 'pi pi-building',
    to: { name: 'projects' },
    permission: P.PROJECTS_READ,
  },
]
