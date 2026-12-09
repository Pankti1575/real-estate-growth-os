"""Permission strings and the default permissions of each built-in role.

The default roles follow the role-permission matrix in SRS section 5.2. Record-level rules from
that matrix ("Own", "Assigned", "Limited") are not permissions: services enforce them, e.g. a
user with `leads:read` but without `leads:read_all` only sees leads assigned to them.

How it works:
- Endpoints declare what they need: `ctx: Annotated[AuthContext, Depends(require(P.LEADS_READ))]`.
- Each tenant gets the roles below when it is created (tenants/service.py). The owner can edit
  a role's permissions or create custom roles (SRS FR-091).
- Permissions for later releases (R1/R2) are defined now so roles are seeded correctly from day
  one; nothing grants them access to anything until their endpoints exist.
- Adding a permission later? Add it here, add it to the right roles, and write a data migration
  that adds it to existing tenants' system roles.
"""

from enum import StrEnum


class P(StrEnum):
    # company, users and configuration (owner)
    COMPANY_MANAGE = "company:manage"  # profile, settings, integrations, master data
    USERS_READ = "users:read"
    USERS_MANAGE = "users:manage"
    ROLES_MANAGE = "roles:manage"
    AUDIT_READ = "audit:read"
    BILLING_READ = "billing:read"
    TEMPLATES_MANAGE = "templates:manage"  # WhatsApp / email / SMS templates
    # projects and inventory
    PROJECTS_READ = "projects:read"
    PROJECTS_WRITE = "projects:write"
    PROJECTS_DELETE = "projects:delete"
    INVENTORY_READ = "inventory:read"
    INVENTORY_WRITE = "inventory:write"
    INVENTORY_BLOCK = "inventory:block"  # block / release a unit
    # leads
    LEADS_CREATE = "leads:create"
    LEADS_READ = "leads:read"  # assigned (or own) leads only
    LEADS_READ_ALL = "leads:read_all"  # every lead in the user's allowed projects
    LEADS_EDIT = "leads:edit"
    LEADS_DELETE = "leads:delete"
    LEADS_ASSIGN = "leads:assign"
    LEADS_IMPORT = "leads:import"
    # follow-ups, site visits, messaging
    FOLLOWUPS_MANAGE = "followups:manage"
    SITE_VISITS_MANAGE = "site_visits:manage"
    MESSAGES_SEND = "messages:send"  # WhatsApp / email to a lead
    # bookings and money
    BOOKINGS_READ = "bookings:read"
    BOOKINGS_WRITE = "bookings:write"
    BOOKINGS_APPROVE = "bookings:approve"  # separation of duties, SRS 5.5
    BOOKINGS_CANCEL = "bookings:cancel"
    PAYMENTS_READ = "payments:read"
    PAYMENTS_WRITE = "payments:write"
    KYC_READ = "kyc:read"  # field-level restriction, SRS SEC-AC-005
    # channel partners, marketing, AI (R1 / R2)
    CHANNEL_PARTNERS_MANAGE = "channel_partners:manage"
    SOCIAL_MEDIA_MANAGE = "social_media:manage"
    SOCIAL_MEDIA_APPROVE = "social_media:approve"
    ADS_MANAGE = "ads:manage"
    AI_INSIGHTS_READ = "ai_insights:read"
    # dashboards and reports
    OWNER_DASHBOARD_READ = "owner_dashboard:read"
    DASHBOARD_READ = "dashboard:read"  # management dashboards; executives see their own data
    REPORTS_READ = "reports:read"
    DATA_EXPORT = "data:export"


ALL_TENANT_PERMISSIONS: frozenset[str] = frozenset(p.value for p in P)

# slug -> (display name, permissions). Comments quote SRS 5.2 where it is not obvious.
DEFAULT_ROLES: dict[str, tuple[str, set[P] | frozenset[str]]] = {
    "owner": ("Builder / Company Owner", ALL_TENANT_PERMISSIONS),
    "project_manager": (
        "Project Manager",
        {
            P.PROJECTS_READ,
            P.PROJECTS_WRITE,
            P.INVENTORY_READ,
            P.INVENTORY_WRITE,
            P.INVENTORY_BLOCK,
            P.LEADS_CREATE,  # Lead Capture: Yes
            P.LEADS_READ,
            P.LEADS_READ_ALL,  # Lead View: Yes
            P.DASHBOARD_READ,
            P.REPORTS_READ,
        },
    ),
    "sales_manager": (
        "Sales Manager",
        {
            P.USERS_READ,  # to pick executives when assigning leads
            P.PROJECTS_READ,
            P.INVENTORY_READ,  # Inventory: View
            P.INVENTORY_BLOCK,
            P.LEADS_CREATE,
            P.LEADS_READ,
            P.LEADS_READ_ALL,
            P.LEADS_EDIT,
            P.LEADS_DELETE,
            P.LEADS_ASSIGN,
            P.LEADS_IMPORT,
            P.FOLLOWUPS_MANAGE,
            P.SITE_VISITS_MANAGE,
            P.MESSAGES_SEND,
            P.BOOKINGS_READ,
            P.BOOKINGS_WRITE,
            P.BOOKINGS_APPROVE,
            P.BOOKINGS_CANCEL,
            P.PAYMENTS_READ,  # Payment: View
            P.CHANNEL_PARTNERS_MANAGE,
            P.AI_INSIGHTS_READ,
            P.DASHBOARD_READ,
            P.REPORTS_READ,
            P.DATA_EXPORT,
        },
    ),
    "sales_executive": (
        "Sales Executive",
        {
            P.PROJECTS_READ,
            P.INVENTORY_READ,  # Inventory: View
            P.INVENTORY_BLOCK,
            P.LEADS_CREATE,
            P.LEADS_READ,  # Lead View: Assigned
            P.LEADS_EDIT,  # Lead Edit: Assigned
            P.FOLLOWUPS_MANAGE,  # Own
            P.SITE_VISITS_MANAGE,  # Own
            P.MESSAGES_SEND,
            P.BOOKINGS_READ,
            P.BOOKINGS_WRITE,
            P.PAYMENTS_READ,  # Payment: View
            P.KYC_READ,  # uploads KYC at booking (FR-047)
            P.AI_INSIGHTS_READ,  # Own
            P.DASHBOARD_READ,  # Limited: own data
            P.REPORTS_READ,  # Own
        },
    ),
    "marketing_manager": (
        "Marketing Manager",
        {
            P.PROJECTS_READ,
            P.LEADS_CREATE,
            P.LEADS_READ,
            P.LEADS_READ_ALL,  # Lead View: Yes; Lead Edit: No
            P.TEMPLATES_MANAGE,  # FR-037, FR-092
            P.SOCIAL_MEDIA_MANAGE,
            P.SOCIAL_MEDIA_APPROVE,  # ROLE-06 approves content
            P.ADS_MANAGE,
            P.AI_INSIGHTS_READ,
            P.DASHBOARD_READ,
            P.REPORTS_READ,
            P.DATA_EXPORT,
        },
    ),
    "social_media_executive": (
        "Social Media Executive",
        {P.PROJECTS_READ, P.SOCIAL_MEDIA_MANAGE},  # cannot approve own content; no leads
    ),
    "accounts_manager": (
        "Accounts Manager",
        {
            P.PROJECTS_READ,
            P.BOOKINGS_READ,
            P.BOOKINGS_WRITE,
            P.BOOKINGS_CANCEL,
            P.PAYMENTS_READ,
            P.PAYMENTS_WRITE,
            P.KYC_READ,
            P.CHANNEL_PARTNERS_MANAGE,
            P.DASHBOARD_READ,
            P.REPORTS_READ,
            P.DATA_EXPORT,
        },
    ),
    "channel_partner": (
        "Channel Partner",
        {P.PROJECTS_READ, P.LEADS_CREATE, P.LEADS_READ, P.REPORTS_READ},  # own leads only
    ),
}
