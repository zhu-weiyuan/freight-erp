"""审计日志测试。"""
import pytest
from datetime import datetime, timedelta


@pytest.fixture
def audit_log(db_session, admin_user):
    from app.models.audit import AuditLog
    log = AuditLog(
        user_id=admin_user.id,
        username=admin_user.username,
        action="create",
        resource_type="order",
        resource_id=1,
        ip_address="127.0.0.1",
        details='{"note": "test"}',
    )
    db_session.add(log)
    db_session.commit()
    return log


def test_audit_log_model(audit_log):
    assert audit_log.id is not None
    assert audit_log.action == "create"
    assert audit_log.resource_type == "order"
    assert audit_log.resource_id == 1


def test_list_audit_logs(client, admin_jwt, audit_log):
    resp = client.get("/api/v1/audit/", headers={"Authorization": f"Bearer {admin_jwt}"})
    assert resp.status_code == 200
    data = resp.json()
    assert "total" in data
    assert "items" in data
    assert data["total"] >= 1


def test_get_audit_log(client, admin_jwt, audit_log):
    resp = client.get(f"/api/v1/audit/{audit_log.id}", headers={"Authorization": f"Bearer {admin_jwt}"})
    assert resp.status_code == 200
    data = resp.json()
    assert data["id"] == audit_log.id
    assert data["action"] == "create"


def test_filter_audit_by_action(client, admin_jwt, audit_log):
    resp = client.get(
        "/api/v1/audit/?action=create",
        headers={"Authorization": f"Bearer {admin_jwt}"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert all(item["action"] == "create" for item in data["items"])


def test_filter_audit_by_resource_type(client, admin_jwt, audit_log):
    resp = client.get(
        "/api/v1/audit/?resource_type=order",
        headers={"Authorization": f"Bearer {admin_jwt}"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert all(item["resource_type"] == "order" for item in data["items"])


def test_filter_audit_by_date_range(client, admin_jwt, audit_log):
    yesterday = (datetime.utcnow() - timedelta(days=1)).isoformat()
    tomorrow = (datetime.utcnow() + timedelta(days=1)).isoformat()
    resp = client.get(
        f"/api/v1/audit/?start_date={yesterday}&end_date={tomorrow}",
        headers={"Authorization": f"Bearer {admin_jwt}"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] >= 1


def test_audit_not_found(client, admin_jwt):
    resp = client.get(
        "/api/v1/audit/99999",
        headers={"Authorization": f"Bearer {admin_jwt}"},
    )
    assert resp.status_code in (404, 500)
