"""add multi-tenant support - tenants table + tenant_id on all business tables

Revision ID: 002_add_multi_tenant
Revises: 001_initial_baseline
Create Date: 2026-05-06
"""
from typing import Sequence, Union

from alembic import op
from sqlalchemy.exc import OperationalError
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '002_add_multi_tenant'
down_revision: Union[str, None] = '001_initial'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


# Tables that need tenant_id added (must already exist from 001)
_TENANTABLES = [
    "users",
    "customers",
    "customer_contacts",
    "follow_up_records",
    "orders",
    "shipments",
    "invoices",
    "documents",
    "audit_logs",
    "charge_templates",
    "credit_limits",
    "credit_transactions",
    "reports",
]


def upgrade() -> None:
    # ── Step 1: Create tenants table ──────────────────────────────
    op.create_table(
        "tenants",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("slug", sa.String(50), unique=True, nullable=False),
        sa.Column("status", sa.String(20), nullable=False, server_default="active"),
        sa.Column("plan", sa.String(20), nullable=False, server_default="free"),
        sa.Column("max_users", sa.Integer, nullable=True),
        sa.Column("max_orders_per_month", sa.Integer, nullable=True),
        sa.Column("contact_name", sa.String(100), nullable=True),
        sa.Column("contact_email", sa.String(200), nullable=True),
        sa.Column("contact_phone", sa.String(50), nullable=True),
        sa.Column("created_at", sa.DateTime, server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime, server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_tenants_slug", "tenants", ["slug"], unique=True)
    op.create_index("ix_tenants_status", "tenants", ["status"])
    op.create_index("ix_tenants_plan", "tenants", ["plan"])

    # ── Step 2: Insert default tenant (id=1) ─────────────────────
    op.execute(
        """INSERT INTO tenants (id, name, slug, status, plan, max_users, max_orders_per_month)
           VALUES (1, '默认租户', 'default', 'active', 'enterprise', NULL, NULL)"""
    )

    # ── Step 3: Add tenant_id to users (nullable first, then backfill) ──
    op.add_column("users", sa.Column("tenant_id", sa.Integer, nullable=True))
    op.add_column("users", sa.Column("is_tenant_admin", sa.Boolean, server_default=sa.text("0"), nullable=False))
    op.execute("UPDATE users SET tenant_id = 1 WHERE tenant_id IS NULL")
    op.create_index("ix_users_tenant_id", "users", ["tenant_id"])
    op.create_foreign_key("fk_users_tenant_id", "users", "tenants", ["tenant_id"], ["id"])

    # ── Step 4: Add tenant_id to all other business tables ────────
    for table_name in _TENANTABLES:
        if table_name == "users":
            continue  # already done
        try:
            op.add_column(table_name, sa.Column("tenant_id", sa.Integer, nullable=True))
            op.execute(f"UPDATE {table_name} SET tenant_id = 1 WHERE tenant_id IS NULL")
            op.create_index(f"ix_{table_name}_tenant_id", table_name, ["tenant_id"])
            op.create_foreign_key(
                f"fk_{table_name}_tenant_id", table_name, "tenants", ["tenant_id"], ["id"]
            )
        except OperationalError:
            # Table might not exist yet (e.g. credit_transactions) — skip silently
            pass


def downgrade() -> None:
    # Remove tenant_id from all tables
    for table_name in _TENANTABLES:
        if table_name == "users":
            try:
                op.drop_constraint(f"fk_{table_name}_tenant_id", table_name, type_="foreignkey")
                op.drop_index(f"ix_{table_name}_tenant_id", table_name=table_name)
                op.drop_column(table_name, "tenant_id")
                op.drop_column(table_name, "is_tenant_admin")
            except OperationalError:
                pass
        else:
            try:
                op.drop_constraint(f"fk_{table_name}_tenant_id", table_name, type_="foreignkey")
                op.drop_index(f"ix_{table_name}_tenant_id", table_name=table_name)
                op.drop_column(table_name, "tenant_id")
            except OperationalError:
                pass

    op.drop_table("tenants")
