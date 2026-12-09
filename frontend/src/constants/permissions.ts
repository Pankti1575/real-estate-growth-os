/**
 * Permission strings. Must match backend app/core/permissions.py exactly (SRS 5.2 role matrix).
 * Use them for route guards (router meta.permission), menu items and buttons:
 *   <Button v-if="auth.can(P.PROJECTS_WRITE)" ... />
 * Hiding a button is only convenience - the backend still checks every request.
 */
export const P = {
  // company, users and configuration (owner)
  COMPANY_MANAGE: 'company:manage',
  USERS_READ: 'users:read',
  USERS_MANAGE: 'users:manage',
  ROLES_MANAGE: 'roles:manage',
  AUDIT_READ: 'audit:read',
  BILLING_READ: 'billing:read',
  TEMPLATES_MANAGE: 'templates:manage',
  // projects and inventory
  PROJECTS_READ: 'projects:read',
  PROJECTS_WRITE: 'projects:write',
  PROJECTS_DELETE: 'projects:delete',
  INVENTORY_READ: 'inventory:read',
  INVENTORY_WRITE: 'inventory:write',
  INVENTORY_BLOCK: 'inventory:block',
  // leads
  LEADS_CREATE: 'leads:create',
  LEADS_READ: 'leads:read',
  LEADS_READ_ALL: 'leads:read_all',
  LEADS_EDIT: 'leads:edit',
  LEADS_DELETE: 'leads:delete',
  LEADS_ASSIGN: 'leads:assign',
  LEADS_IMPORT: 'leads:import',
  // follow-ups, site visits, messaging
  FOLLOWUPS_MANAGE: 'followups:manage',
  SITE_VISITS_MANAGE: 'site_visits:manage',
  MESSAGES_SEND: 'messages:send',
  // bookings and money
  BOOKINGS_READ: 'bookings:read',
  BOOKINGS_WRITE: 'bookings:write',
  BOOKINGS_APPROVE: 'bookings:approve',
  BOOKINGS_CANCEL: 'bookings:cancel',
  PAYMENTS_READ: 'payments:read',
  PAYMENTS_WRITE: 'payments:write',
  KYC_READ: 'kyc:read',
  // channel partners, marketing, AI (R1 / R2)
  CHANNEL_PARTNERS_MANAGE: 'channel_partners:manage',
  SOCIAL_MEDIA_MANAGE: 'social_media:manage',
  SOCIAL_MEDIA_APPROVE: 'social_media:approve',
  ADS_MANAGE: 'ads:manage',
  AI_INSIGHTS_READ: 'ai_insights:read',
  // dashboards and reports
  OWNER_DASHBOARD_READ: 'owner_dashboard:read',
  DASHBOARD_READ: 'dashboard:read',
  REPORTS_READ: 'reports:read',
  DATA_EXPORT: 'data:export',
} as const

export type Permission = (typeof P)[keyof typeof P]
