"""Pytest configuration — shared fixtures for all tests.

Uses in-memory SQLite to avoid data residue between test runs.
DATABASE_URL MUST be set BEFORE importing any app modules.
"""
import os
import tempfile
_test_db_path = os.path.join(tempfile.gettempdir(), "freightflow_test.db")
if os.path.exists(_test_db_path):
    os.remove(_test_db_path)
os.environ["DATABASE_URL"] = f"sqlite:///{_test_db_path}"
os.environ["SECRET_KEY"] = "test-secret-key-for-testing-purposes-only-1234567890"

# Import after env vars are set
from app.database import engine, SessionLocal, Base

# Import all models to register with Base.metadata
from app.models import (  # noqa: F401
    user, customer, order, shipment, invoice,
    document, audit, report, charge_template,
)

# Create tables IMMEDIATELY at module import time (before any test runs)
Base.metadata.create_all(bind=engine)


import pytest
from fastapi.testclient import TestClient
from app.main import app


@pytest.fixture
def db_session():
    """Fresh database session per test."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@pytest.fixture
def admin_user(db_session):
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
    )
    db_session.add(admin)
    db_session.commit()
    db_session.refresh(admin)
    return admin


@pytest.fixture(scope="session")
def _shared_client():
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
    from app.core.security import get_password_hash

    existing = db.query(User).filter(User.username == "testadmin").first()
    if not existing:
        admin = User(
            username="testadmin",
            email="admin@test.com",
            hashed_password=get_password_hash("admin123"),
            role=UserRole.SUPER_ADMIN,
            is_active=True,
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
    from app.core.security import get_password_hash

    existing = db.query(User).filter(User.username == "viewer_user").first()
    if not existing:
        viewer = User(
            username="viewer_user",
            email="viewer@test.com",
            hashed_password=get_password_hash("pass123456"),
            role=UserRole.VIEWER,
            is_active=True,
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
