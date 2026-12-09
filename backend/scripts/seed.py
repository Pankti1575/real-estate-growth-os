"""Create demo data for local development and staging. Safe to run more than once.

    python -m scripts.seed

Creates: the agency Super Admin, one demo builder ("Demo Builders") with a user for each main
role, and two demo projects. Every password is SEED_PASSWORD from .env.
"""

from sqlalchemy import select

from app.core.config import settings
from app.core.database import session_scope, set_tenant_context
from app.core.deps import AuthContext
from app.core.security import hash_password
from app.modules.projects import service as projects
from app.modules.projects.models import Project, ProjectStatus, ProjectType
from app.modules.projects.schemas import ProjectCreate
from app.modules.tenants.models import Tenant
from app.modules.tenants.service import create_default_roles
from app.modules.users.models import User

DEMO_SLUG = "demo-builders"
DEMO_DOMAIN = "demo-builders.example.com"
DEMO_USERS = [
    ("owner", "Owner", "Demo", "owner"),
    ("pm", "Priya", "Project Manager", "project_manager"),
    ("sales.manager", "Sameer", "Sales Manager", "sales_manager"),
    ("exec1", "Esha", "Executive", "sales_executive"),
    ("exec2", "Rohan", "Executive", "sales_executive"),
    ("marketing", "Meera", "Marketing", "marketing_manager"),
    ("accounts", "Arjun", "Accounts", "accounts_manager"),
]
DEMO_PROJECTS = [
    ProjectCreate(
        name="Shree Heights",
        code="SH-01",
        project_type=ProjectType.RESIDENTIAL,
        status=ProjectStatus.UNDER_CONSTRUCTION,
        rera_number="PR/GJ/GANDHINAGAR/DEMO/0001",
        city="Gandhinagar",
        state="Gujarat",
        pincode="382421",
        amenities=["Clubhouse", "Swimming pool", "Gym", "Children's play area"],
    ),
    ProjectCreate(
        name="Sargasan Business Hub",
        code="SBH",
        project_type=ProjectType.COMMERCIAL,
        status=ProjectStatus.UPCOMING,
        rera_number="PR/GJ/GANDHINAGAR/DEMO/0002",
        city="Gandhinagar",
        state="Gujarat",
        amenities=["Power backup", "Visitor parking"],
    ),
]


def main() -> None:
    password_hash = hash_password(settings.seed_password.get_secret_value())

    # System work: creates platform users and a tenant, so row-level security is bypassed.
    with session_scope(system=True) as db:
        if not db.scalar(select(User.id).where(User.email == settings.seed_superadmin_email)):
            db.add(
                User(
                    email=settings.seed_superadmin_email,
                    first_name="Previa",
                    last_name="Super Admin",
                    hashed_password=password_hash,
                    is_super_admin=True,
                )
            )

        tenant = db.scalar(select(Tenant).where(Tenant.slug == DEMO_SLUG))
        if tenant is None:
            tenant = Tenant(
                name="Demo Builders", slug=DEMO_SLUG, contact_email=f"owner@{DEMO_DOMAIN}"
            )
            db.add(tenant)
            db.flush()
            roles = create_default_roles(db, tenant.id)
            db.flush()
            for local_part, first_name, last_name, role_slug in DEMO_USERS:
                db.add(
                    User(
                        tenant_id=tenant.id,
                        role_id=roles[role_slug].id,
                        email=f"{local_part}@{DEMO_DOMAIN}",
                        first_name=first_name,
                        last_name=last_name,
                        hashed_password=password_hash,
                    )
                )
        db.flush()

        owner = db.scalar(select(User).where(User.email == f"owner@{DEMO_DOMAIN}"))
        if owner is None or owner.role is None:
            raise SystemExit("Demo owner is missing - drop the demo tenant and run again")
        ctx = AuthContext(
            user=owner, tenant_id=tenant.id, permissions=frozenset(owner.role.permissions)
        )
        set_tenant_context(db, tenant.id)  # projects are tenant data: act as the demo owner
        for data in DEMO_PROJECTS:
            exists = db.scalar(
                select(Project.id).where(Project.tenant_id == tenant.id, Project.code == data.code)
            )
            if not exists:
                projects.create_project(db, ctx, data)

    print("Seed complete. Sign in with any of these (password = SEED_PASSWORD):")
    print(f"  {settings.seed_superadmin_email:<40} Super Admin (platform)")
    for local_part, _, _, role_slug in DEMO_USERS:
        print(f"  {local_part + '@' + DEMO_DOMAIN:<40} {role_slug}")


if __name__ == "__main__":
    main()
