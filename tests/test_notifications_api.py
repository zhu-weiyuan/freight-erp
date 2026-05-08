"""通知管理 API 测试。"""


def test_get_notification_summary(client, admin_jwt):
    """GET /notifications/summary should return counts."""
    resp = client.get(
        "/api/v1/notifications/summary",
        headers={"Authorization": f"Bearer {admin_jwt}"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert "total_unread" in data
    assert "order_changes" in data
    assert "warnings" in data
    assert "overdue_invoices" in data
    assert "credit_warnings" in data


def test_list_notifications(client, admin_jwt):
    """GET /notifications/ should return notification list."""
    resp = client.get(
        "/api/v1/notifications/",
        headers={"Authorization": f"Bearer {admin_jwt}"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert "total" in data
    assert "unread_count" in data
    assert "items" in data
    assert isinstance(data["items"], list)


def test_list_notifications_unread_only(client, admin_jwt):
    """GET /notifications/?unread_only=true should filter unread."""
    resp = client.get(
        "/api/v1/notifications/?unread_only=true",
        headers={"Authorization": f"Bearer {admin_jwt}"},
    )
    assert resp.status_code == 200
    data = resp.json()
    for item in data["items"]:
        assert item["is_read"] is False


def test_list_notifications_type_filter(client, admin_jwt):
    """GET /notifications/?type_filter=order should filter by type."""
    resp = client.get(
        "/api/v1/notifications/?type_filter=order",
        headers={"Authorization": f"Bearer {admin_jwt}"},
    )
    assert resp.status_code == 200
    data = resp.json()
    for item in data["items"]:
        assert item["type"] == "order"


def test_mark_notification_read(client, admin_jwt, db_session, default_tenant):
    """PATCH /notifications/{id}/read should mark as read."""
    from app.services.notification_service import NotificationService
    from app.models.user import User

    user = db_session.query(User).filter(User.username == "testadmin").first()
    assert user is not None

    service = NotificationService(db_session)
    notif = service.create(
        tenant_id=default_tenant.id,
        user_id=user.id,
        type_="order",
        title="Test notification",
        message="This is a test",
    )
    db_session.commit()

    # Mark as read
    resp = client.patch(
        f"/api/v1/notifications/{notif.id}/read",
        headers={"Authorization": f"Bearer {admin_jwt}"},
    )
    assert resp.status_code == 200

    # Verify it's no longer in unread list
    resp = client.get(
        "/api/v1/notifications/?unread_only=true",
        headers={"Authorization": f"Bearer {admin_jwt}"},
    )
    data = resp.json()
    ids = [item["id"] for item in data["items"]]
    assert notif.id not in ids


def test_mark_all_read(client, admin_jwt, db_session, default_tenant):
    """POST /notifications/read-all should mark all as read."""
    from app.services.notification_service import NotificationService
    from app.models.user import User

    user = db_session.query(User).filter(User.username == "testadmin").first()
    service = NotificationService(db_session)
    for i in range(3):
        service.create(
            tenant_id=default_tenant.id,
            user_id=user.id,
            type_="system",
            title=f"Test {i}",
            message=f"Message {i}",
        )
    db_session.commit()

    # Mark all read
    resp = client.post(
        "/api/v1/notifications/read-all",
        headers={"Authorization": f"Bearer {admin_jwt}"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["count"] >= 3

    # Verify all are read
    resp = client.get(
        "/api/v1/notifications/?unread_only=true",
        headers={"Authorization": f"Bearer {admin_jwt}"},
    )
    assert resp.json()["unread_count"] == 0


def test_batch_mark_read(client, admin_jwt, db_session, default_tenant):
    """POST /notifications/batch-read should mark specific ones as read."""
    from app.services.notification_service import NotificationService
    from app.models.user import User

    user = db_session.query(User).filter(User.username == "testadmin").first()
    service = NotificationService(db_session)
    ids = []
    for i in range(3):
        notif = service.create(
            tenant_id=default_tenant.id,
            user_id=user.id,
            type_="system",
            title=f"Batch test {i}",
            message=f"Message {i}",
        )
        ids.append(notif.id)
    db_session.commit()

    # Mark first two as read
    resp = client.post(
        "/api/v1/notifications/batch-read",
        json={"ids": ids[:2]},
        headers={"Authorization": f"Bearer {admin_jwt}"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["count"] == 2

    # One should still be unread
    resp = client.get(
        "/api/v1/notifications/?unread_only=true",
        headers={"Authorization": f"Bearer {admin_jwt}"},
    )
    remaining_ids = [item["id"] for item in resp.json()["items"]]
    assert ids[2] in remaining_ids
    assert ids[0] not in remaining_ids


def test_notifications_requires_auth(client):
    """Notifications endpoints require authentication."""
    resp = client.get("/api/v1/notifications/")
    assert resp.status_code in (401, 403)


def test_mark_nonexistent_read_returns_404(client, admin_jwt):
    """Marking a non-existent notification should return 404."""
    resp = client.patch(
        "/api/v1/notifications/99999/read",
        headers={"Authorization": f"Bearer {admin_jwt}"},
    )
    assert resp.status_code == 404


def test_cleanup_requires_admin(client, admin_jwt):
    """Cleanup endpoint should work for admins."""
    resp = client.delete(
        "/api/v1/notifications/cleanup?days=30",
        headers={"Authorization": f"Bearer {admin_jwt}"},
    )
    assert resp.status_code == 200


def test_notification_pagination(client, admin_jwt):
    """Notifications support pagination."""
    resp = client.get(
        "/api/v1/notifications/?skip=0&limit=10",
        headers={"Authorization": f"Bearer {admin_jwt}"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert len(data["items"]) <= 10
