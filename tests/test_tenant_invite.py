"""Tenant invitation tests."""
import pytest


def test_create_invite(db_session, admin_user):
    """Super admin can create an invite for a tenant."""
    from app.models.tenant import Tenant, TenantPlan, TenantStatus
    from app.models.tenant_invite import TenantInvite, InviteStatus

    tenant = Tenant(
        name="Test Co",
        slug="test-co",
        status=TenantStatus.ACTIVE,
        plan=TenantPlan.FREE,
    )
    db_session.add(tenant)
    db_session.commit()
    db_session.refresh(tenant)

    invite = TenantInvite.create_invite(
        tenant_id=tenant.id,
        email="newuser@example.com",
        role="viewer",
        created_by=admin_user.id,
        expires_days=7,
    )
    db_session.add(invite)
    db_session.commit()

    assert invite.status == InviteStatus.PENDING
    assert invite.is_valid() is True
    assert len(invite.token) > 0


def test_invite_expires(db_session, admin_user):
    """Invite should expire after the set time."""
    from datetime import datetime, timedelta
    from app.models.tenant import Tenant, TenantPlan, TenantStatus
    from app.models.tenant_invite import TenantInvite, InviteStatus

    tenant = Tenant(name="T", slug="t-expire", status=TenantStatus.ACTIVE, plan=TenantPlan.FREE)
    db_session.add(tenant)
    db_session.commit()
    db_session.refresh(tenant)

    invite = TenantInvite(
        tenant_id=tenant.id,
        token="expired-token",
        email="x@y.com",
        role="viewer",
        status=InviteStatus.PENDING,
        expires_at=datetime.utcnow() - timedelta(days=1),  # Already expired
        created_by=admin_user.id,
    )
    db_session.add(invite)
    db_session.commit()

    assert invite.is_valid() is False


def test_invite_revoked_not_valid(db_session, admin_user):
    """Revoked invites should not be valid."""
    from app.models.tenant import Tenant, TenantPlan, TenantStatus
    from app.models.tenant_invite import TenantInvite, InviteStatus

    tenant = Tenant(name="T", slug="t-revoked", status=TenantStatus.ACTIVE, plan=TenantPlan.FREE)
    db_session.add(tenant)
    db_session.commit()
    db_session.refresh(tenant)

    invite = TenantInvite.create_invite(
        tenant_id=tenant.id,
        email="revoked@example.com",
        created_by=admin_user.id,
    )
    db_session.add(invite)
    db_session.commit()

    assert invite.is_valid() is True
    invite.status = InviteStatus.REVOKED
    assert invite.is_valid() is False


def test_accept_invite_flow(db_session):
    """Full flow: create invite → accept → user created in tenant."""
    from app.models.tenant import Tenant, TenantPlan, TenantStatus
    from app.models.tenant_invite import TenantInvite, InviteStatus
    from app.models.user import User, UserRole

    # Create tenant
    tenant = Tenant(name="Acme", slug="acme", status=TenantStatus.ACTIVE, plan=TenantPlan.FREE)
    db_session.add(tenant)
    db_session.commit()
    db_session.refresh(tenant)

    # Create invite
    invite = TenantInvite.create_invite(
        tenant_id=tenant.id,
        email="joiner@acme.com",
        role="viewer",
        created_by=1,  # dummy creator id for test
        expires_days=7,
    )
    db_session.add(invite)
    db_session.commit()
    db_session.refresh(invite)

    # Simulate accept
    from app.core.security import get_password_hash
    user = User(
        username="joiner",
        email=invite.email,
        hashed_password=get_password_hash("password123"),
        full_name="Joiner Person",
        role=UserRole.VIEWER,
        tenant_id=invite.tenant_id,
        is_tenant_admin=False,
    )
    db_session.add(user)
    db_session.flush()

    invite.status = InviteStatus.ACCEPTED
    invite.accepted_by = user.id
    db_session.commit()

    assert invite.status == InviteStatus.ACCEPTED
    assert user.tenant_id == tenant.id


def test_invite_token_uniqueness(db_session, admin_user):
    """Each invite should have a unique token."""
    from app.models.tenant import Tenant, TenantPlan, TenantStatus
    from app.models.tenant_invite import TenantInvite

    tenant = Tenant(name="T", slug="t-unique", status=TenantStatus.ACTIVE, plan=TenantPlan.FREE)
    db_session.add(tenant)
    db_session.commit()
    db_session.refresh(tenant)

    tokens = set()
    for i in range(10):
        invite = TenantInvite.create_invite(
            tenant_id=tenant.id,
            email=f"user{i}@example.com",
            created_by=admin_user.id,
        )
        tokens.add(invite.token)

    assert len(tokens) == 10  # All unique
