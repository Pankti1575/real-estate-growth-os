"""SQL for PostgreSQL row-level security on tenant tables. Used by migrations.

Every migration that creates a tenant-owned table (one with `tenant_id`) ends with:

    from app.core.rls import enable_tenant_rls
    ...
    op.execute(enable_tenant_rls("leads"))

and its downgrade starts with `op.execute(disable_tenant_rls("leads"))`.
"""

_POLICY_CONDITION = (
    "current_setting('app.bypass_rls', true) = 'on' "
    "OR tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid"
)


def enable_tenant_rls(table: str) -> str:
    # FORCE applies the policy to the table owner too, so even migration-time data fixes must
    # opt in with app.bypass_rls. An unset tenant matches no rows: the safe default.
    return (
        f'ALTER TABLE "{table}" ENABLE ROW LEVEL SECURITY; '
        f'ALTER TABLE "{table}" FORCE ROW LEVEL SECURITY; '
        f'CREATE POLICY tenant_isolation ON "{table}" '
        f"USING ({_POLICY_CONDITION}) WITH CHECK ({_POLICY_CONDITION});"
    )


def disable_tenant_rls(table: str) -> str:
    return (
        f'DROP POLICY IF EXISTS tenant_isolation ON "{table}"; '
        f'ALTER TABLE "{table}" NO FORCE ROW LEVEL SECURITY; '
        f'ALTER TABLE "{table}" DISABLE ROW LEVEL SECURITY;'
    )
