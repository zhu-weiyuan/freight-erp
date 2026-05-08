"""Pytest configuration — shared fixtures for all tests.

Uses in-memory SQLite to avoid data residue between test runs.
DATABASE_URL MUST be set BEFORE importing any app modules.
"""
import os
import tempfile
_test_db_path = os.path.join(tempfile.gettempdir(), "freightflow_test.db")
try:
    if os.path.exists(_test_db_path):
        os.remove(_test_db_path)
except PermissionError:
    _test_db_path = os.path.join(tempfile.gettempdir(), f"freightflow_test_{os.getpid()}.db")
os.environ["DATABASE_URL"] = f"sqlite:///{_test_db_path}"
os.environ["SECRET_KEY"] = "test-secret-key-for-testing-purposes-only-1234567890"

# Import after env vars are set
from app.database import engine, SessionLocal, Base

# Import all models to register with Base.metadata
from app.models import (  # noqa: F401
    tenant, user, customer, order, shipment, invoice,
    document, audit, report, charge_template,
    exchange_rate, credit_limit, tenant_invite, notification,
)

# Create tables IMMEDIATELY at module import time (before any test runs)
Base.metadata.create_all(bind=engine)


import pytest
from fastapi.testclient import TestClient
from app.main import app


@pytest.fixture
def db_session():
    """Database session per test with automatic rollback for isolation."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.rollback()  # Rollback any uncommitted changes for test isolation
        db.close()


@pytest.fixture
def default_tenant(db_session):
    """Create or get the default tenant for tests."""
    from app.models.tenant import Tenant, TenantPlan, TenantStatus
    t = db_session.query(Tenant).filter(Tenant.slug == "default").first()
    if not t:
        t = Tenant(
            name="默认租户",
            slug="default",
            status=TenantStatus.ACTIVE,
            plan=TenantPlan.ENTERPRISE,
            max_users=None,
            max_orders_per_month=None,
        )
        db_session.add(t)
        db_session.commit()
        db_session.refresh(t)
    return t


@pytest.fixture
def admin_user(db_session, default_tenant):
    """Get or create a super_admin user for tests."""
    from app.models.user import User, UserRole
    from app.core.security import get_password_hash

    # Try to get existing admin first (created by _admin_token)
    admin = db_session.query(User).filter(User.username == "testadmin").first()
    if admin:
        return admin
    admin = User(
        username="testadmin",
        email="admin@test.com",
        hashed_password=get_password_hash("admin123"),
        role=UserRole.SUPER_ADMIN,
        is_active=True,
        tenant_id=default_tenant.id,
    )
    db_session.add(admin)
    db_session.commit()
    db_session.refresh(admin)
    return admin


@pytest.fixture(scope="session")
def _ensure_default_tenant():
    """Ensure default tenant exists before session-scoped fixtures run."""
    db = SessionLocal()
    from app.models.tenant import Tenant, TenantPlan, TenantStatus
    t = db.query(Tenant).filter(Tenant.slug == "default").first()
    if not t:
        t = Tenant(
            name="默认租户",
            slug="default",
            status=TenantStatus.ACTIVE,
            plan=TenantPlan.ENTERPRISE,
            max_users=None,
            max_orders_per_month=None,
        )
        db.add(t)
        db.commit()
        db.flush()
    db.close()
    return None


@pytest.fixture(scope="session")
def _shared_client(_ensure_default_tenant):
    """Session-scoped TestClient to reuse across tests."""
    with TestClient(app) as c:
        yield c


@pytest.fixture
def client(_shared_client):
    return _shared_client


@pytest.fixture(scope="session")
def _admin_token(_shared_client):
    """Create admin user and get JWT token once per session."""
    db = SessionLocal()
    from app.models.user import User, UserRole
    from app.models.tenant import Tenant
    from app.core.security import get_password_hash

    tenant = db.query(Tenant).filter(Tenant.slug == "default").first()
    existing = db.query(User).filter(User.username == "testadmin").first()
    if not existing:
        admin = User(
            username="testadmin",
            email="admin@test.com",
            hashed_password=get_password_hash("admin123"),
            role=UserRole.SUPER_ADMIN,
            is_active=True,
            tenant_id=tenant.id if tenant else None,
        )
        db.add(admin)
        db.commit()
    db.close()

    resp = _shared_client.post("/api/v1/auth/login", json={
        "username": "testadmin",
        "password": "admin123",
    })
    if resp.status_code != 200:
        raise RuntimeError(f"Admin login failed: {resp.status_code} {resp.text}")
    return resp.json()["access_token"]


@pytest.fixture
def admin_jwt(_admin_token):
    return _admin_token


@pytest.fixture(scope="session")
def _viewer_token(_shared_client):
    """Create viewer user and get JWT token once per session."""
    db = SessionLocal()
    from app.models.user import User, UserRole
    from app.models.tenant import Tenant
    from app.core.security import get_password_hash

    tenant = db.query(Tenant).filter(Tenant.slug == "default").first()
    existing = db.query(User).filter(User.username == "viewer_user").first()
    if not existing:
        viewer = User(
            username="viewer_user",
            email="viewer@test.com",
            hashed_password=get_password_hash("pass123456"),
            role=UserRole.VIEWER,
            is_active=True,
            tenant_id=tenant.id if tenant else None,
        )
        db.add(viewer)
        db.commit()
    db.close()

    resp = _shared_client.post("/api/v1/auth/login", json={
        "username": "viewer_user",
        "password": "pass123456",
    })
    if resp.status_code != 200:
        raise RuntimeError(f"Viewer login failed: {resp.status_code} {resp.text}")
    return resp.json()["access_token"]


@pytest.fixture
def viewer_jwt(_viewer_token):
    return _viewer_token
