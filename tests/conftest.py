"""Pytest configuration — shared fixtures for all tests."""
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.database import init_db, SessionLocal


@pytest.fixture(scope="session", autouse=True)
def _ensure_tables():
    """Create all tables once per test session."""
    init_db()


@pytest.fixture
def db_session():
    """Database session for tests."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@pytest.fixture
def admin_user(db_session):
    """Create or get admin user."""
    from app.models.user import User, UserRole
    from app.core.security import get_password_hash

    existing = db_session.query(User).filter(User.username == "testadmin").first()
    if existing:
        return existing
    admin = User(
        username="testadmin", email="admin@test.com",
        hashed_password=get_password_hash("admin123"),
        role=UserRole.SUPER_ADMIN, is_active=True,
    )
    db_session.add(admin)
    db_session.commit()
    db_session.refresh(admin)
    return admin


@pytest.fixture
def client():
    """FastAPI TestClient."""
    with TestClient(app) as c:
        yield c


@pytest.fixture
def admin_jwt(client):
    """Login as admin and return JWT token. Creates admin if needed."""
    from app.database import SessionLocal
    from app.models.user import User, UserRole
    from app.core.security import get_password_hash

    # Ensure admin exists
    db = SessionLocal()
    existing = db.query(User).filter(User.username == "testadmin").first()
    if not existing:
        admin = User(
            username="testadmin", email="admin@test.com",
            hashed_password=get_password_hash("admin123"),
            role=UserRole.SUPER_ADMIN, is_active=True,
        )
        db.add(admin)
        db.commit()
    db.close()

    # Login via API
    resp = client.post("/api/v1/auth/login", json={"username": "testadmin", "password": "admin123"})
    if resp.status_code != 200:
        raise RuntimeError(f"Admin login failed: {resp.status_code} {resp.json()}")
    return resp.json()["access_token"]


@pytest.fixture
def viewer_jwt(client):
    """Login as viewer and return JWT token. Creates viewer if needed."""
    from app.database import SessionLocal
    from app.models.user import User, UserRole
    from app.core.security import get_password_hash

    db = SessionLocal()
    existing = db.query(User).filter(User.username == "viewer_user").first()
    if not existing:
        viewer = User(
            username="viewer_user", email="viewer@test.com",
            hashed_password=get_password_hash("pass123456"),
            role=UserRole.VIEWER, is_active=True,
        )
        db.add(viewer)
        db.commit()
    db.close()

    resp = client.post("/api/v1/auth/login", json={"username": "viewer_user", "password": "pass123456"})
    if resp.status_code != 200:
        raise RuntimeError(f"Viewer login failed: {resp.status_code} {resp.json()}")
    return resp.json()["access_token"]
