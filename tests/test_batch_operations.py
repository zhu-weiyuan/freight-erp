"""批量操作测试 — 订单批量状态流转 + 批量查询。"""
import time
import pytest
from sqlalchemy.orm import Session

from app.models.customer import Customer
from app.models.order import Order, OrderStatus, TransportMode


_counter = 0


def _create_customer(db: Session) -> Customer:
    global _counter
    _counter += 1
    cust = Customer(name=f"Test Customer {_counter}")
    db.add(cust)
    db.commit()
    db.refresh(cust)
    return cust


def _create_order(db: Session, customer: Customer, status=OrderStatus.PENDING,
                  pol="Shanghai", pod="Los Angeles", user_id: int = None) -> Order:
    global _counter
    _counter += 1
    ts = int(time.time() * 1000)
    order = Order(
        order_no=f"BATCH-{ts}-{_counter}",
        shipper_id=customer.id,
        transport_mode=TransportMode.SEA,
        port_of_loading=pol,
        port_of_discharge=pod,
        status=status,
        sales_person_id=user_id,
        operator_id=user_id,
    )
    db.add(order)
    db.commit()
    db.refresh(order)
    return order


# ─── Service Layer Tests ──────────────────────────────────────

class TestBatchTransitionService:
    def test_batch_transition_all_success(self, db_session, admin_user):
        from app.services.order_service import OrderService
        cust = _create_customer(db_session)
        orders = [_create_order(db_session, cust, OrderStatus.PENDING, user_id=admin_user.id) for _ in range(3)]

        service = OrderService(db_session)
        result = service.batch_transition_status(
            order_ids=[o.id for o in orders],
            new_status=OrderStatus.BOOKING,
            operator_id=admin_user.id,
        )

        assert result["total"] == 3
        assert result["succeeded"] == 3
        assert result["failed"] == 0
        for r in result["results"]:
            assert r["success"] is True
            assert r["old_status"] == "pending"
            assert r["new_status"] == "booking"

    def test_batch_transition_invalid_rejects_all(self, db_session, admin_user):
        from app.services.order_service import OrderService
        cust = _create_customer(db_session)
        orders = [_create_order(db_session, cust, OrderStatus.PENDING, user_id=admin_user.id) for _ in range(3)]

        service = OrderService(db_session)
        result = service.batch_transition_status(
            order_ids=[o.id for o in orders],
            new_status=OrderStatus.COMPLETED,
            operator_id=admin_user.id,
            skip_invalid=False,
        )

        assert result["succeeded"] == 0
        assert result["failed"] > 0
        for o in orders:
            db_session.refresh(o)
            assert o.status == OrderStatus.PENDING

    def test_batch_transition_skip_invalid(self, db_session, admin_user):
        from app.services.order_service import OrderService
        cust = _create_customer(db_session)
        o1 = _create_order(db_session, cust, OrderStatus.PENDING, user_id=admin_user.id)
        o2 = _create_order(db_session, cust, OrderStatus.COMPLETED, user_id=admin_user.id)
        o3 = _create_order(db_session, cust, OrderStatus.PENDING, user_id=admin_user.id)

        service = OrderService(db_session)
        result = service.batch_transition_status(
            order_ids=[o1.id, o2.id, o3.id],
            new_status=OrderStatus.BOOKING,
            operator_id=admin_user.id,
            skip_invalid=True,
        )

        assert result["succeeded"] == 2
        assert result["failed"] == 1
        db_session.refresh(o1)
        db_session.refresh(o3)
        assert o1.status == OrderStatus.BOOKING
        assert o3.status == OrderStatus.BOOKING
        db_session.refresh(o2)
        assert o2.status == OrderStatus.COMPLETED

    def test_batch_transition_nonexistent_order(self, db_session, admin_user):
        from app.services.order_service import OrderService
        cust = _create_customer(db_session)
        o1 = _create_order(db_session, cust, OrderStatus.PENDING, user_id=admin_user.id)

        service = OrderService(db_session)
        result = service.batch_transition_status(
            order_ids=[o1.id, 99999],
            new_status=OrderStatus.BOOKING,
            operator_id=admin_user.id,
            skip_invalid=True,
        )

        assert result["succeeded"] == 1
        assert result["failed"] == 1

    def test_batch_transition_empty_list(self, db_session):
        from app.services.order_service import OrderService
        service = OrderService(db_session)
        result = service.batch_transition_status(
            order_ids=[],
            new_status=OrderStatus.BOOKING,
        )
        assert result["total"] == 0
        assert result["succeeded"] == 0
        assert result["failed"] == 0


# ─── Batch Query Service Tests (isolated — delete all test data first) ──

class TestBatchQueryService:
    def _clean(self, db):
        db.query(Order).delete()
        db.query(Customer).delete()
        db.commit()

    def test_query_by_status(self, db_session, admin_user):
        from app.services.order_service import OrderService
        self._clean(db_session)
        cust = _create_customer(db_session)
        _create_order(db_session, cust, OrderStatus.PENDING, user_id=admin_user.id)
        _create_order(db_session, cust, OrderStatus.BOOKING, user_id=admin_user.id)
        _create_order(db_session, cust, OrderStatus.PENDING, user_id=admin_user.id)

        service = OrderService(db_session)
        result = service.query_orders_for_batch(status=OrderStatus.PENDING)
        assert result["total"] == 2

    def test_query_by_port(self, db_session, admin_user):
        from app.services.order_service import OrderService
        self._clean(db_session)
        cust = _create_customer(db_session)
        _create_order(db_session, cust, OrderStatus.PENDING, pol="Shanghai", pod="Los Angeles", user_id=admin_user.id)
        _create_order(db_session, cust, OrderStatus.PENDING, pol="Ningbo", pod="Los Angeles", user_id=admin_user.id)
        _create_order(db_session, cust, OrderStatus.PENDING, pol="Shanghai", pod="New York", user_id=admin_user.id)

        service = OrderService(db_session)
        result = service.query_orders_for_batch(port_of_loading="Shanghai")
        assert result["total"] == 2
        result2 = service.query_orders_for_batch(port_of_discharge="Los Angeles")
        assert result2["total"] == 2

    def test_query_combined_filters(self, db_session, admin_user):
        from app.services.order_service import OrderService
        self._clean(db_session)
        cust = _create_customer(db_session)
        _create_order(db_session, cust, OrderStatus.PENDING, pol="Shanghai", pod="Los Angeles", user_id=admin_user.id)
        _create_order(db_session, cust, OrderStatus.BOOKING, pol="Shanghai", pod="Los Angeles", user_id=admin_user.id)

        service = OrderService(db_session)
        result = service.query_orders_for_batch(
            status=OrderStatus.PENDING,
            port_of_loading="Shanghai",
        )
        assert result["total"] == 1

    def test_query_no_matches(self, db_session, admin_user):
        from app.services.order_service import OrderService
        self._clean(db_session)
        cust = _create_customer(db_session)
        _create_order(db_session, cust, OrderStatus.PENDING, user_id=admin_user.id)

        service = OrderService(db_session)
        result = service.query_orders_for_batch(status=OrderStatus.COMPLETED)
        assert result["total"] == 0
        assert result["order_ids"] == []


# ─── API Endpoint Tests (isolated) ──────────────────────────────

class TestBatchAPI:
    def _clean(self, db):
        db.query(Order).delete()
        db.query(Customer).delete()
        db.commit()

    def test_batch_status_update_success(self, client, db_session, admin_jwt, admin_user):
        self._clean(db_session)
        cust = _create_customer(db_session)
        orders = [_create_order(db_session, cust, OrderStatus.PENDING, user_id=admin_user.id) for _ in range(2)]

        resp = client.post(
            "/api/v1/orders/batch/status",
            json={
                "order_ids": [o.id for o in orders],
                "new_status": "booking",
            },
            headers={"Authorization": f"Bearer {admin_jwt}"},
        )

        assert resp.status_code == 200
        data = resp.json()
        assert data["total"] == 2
        assert data["succeeded"] == 2

    def test_batch_status_update_skip_invalid(self, client, db_session, admin_jwt, admin_user):
        self._clean(db_session)
        cust = _create_customer(db_session)
        o1 = _create_order(db_session, cust, OrderStatus.PENDING, user_id=admin_user.id)
        o2 = _create_order(db_session, cust, OrderStatus.COMPLETED, user_id=admin_user.id)

        resp = client.post(
            "/api/v1/orders/batch/status",
            json={
                "order_ids": [o1.id, o2.id],
                "new_status": "booking",
                "skip_invalid": True,
            },
            headers={"Authorization": f"Bearer {admin_jwt}"},
        )

        assert resp.status_code == 200
        data = resp.json()
        assert data["succeeded"] == 1
        assert data["failed"] == 1

    def test_batch_status_update_unauthorized(self, client):
        resp = client.post(
            "/api/v1/orders/batch/status",
            json={"order_ids": [1], "new_status": "booking"},
        )
        assert resp.status_code in (401, 403)

    def test_batch_status_update_invalid_status(self, client, admin_jwt):
        resp = client.post(
            "/api/v1/orders/batch/status",
            json={"order_ids": [1], "new_status": "invalid_status"},
            headers={"Authorization": f"Bearer {admin_jwt}"},
        )
        assert resp.status_code == 422

    def test_batch_query_by_status(self, client, db_session, admin_jwt, admin_user):
        self._clean(db_session)
        cust = _create_customer(db_session)
        _create_order(db_session, cust, OrderStatus.PENDING, user_id=admin_user.id)
        _create_order(db_session, cust, OrderStatus.BOOKING, user_id=admin_user.id)

        resp = client.post(
            "/api/v1/orders/batch/query",
            json={"status": "pending"},
            headers={"Authorization": f"Bearer {admin_jwt}"},
        )

        assert resp.status_code == 200
        data = resp.json()
        assert data["total"] == 1

    def test_batch_query_by_port(self, client, db_session, admin_jwt, admin_user):
        self._clean(db_session)
        cust = _create_customer(db_session)
        _create_order(db_session, cust, OrderStatus.PENDING, pol="Shanghai", pod="Los Angeles", user_id=admin_user.id)
        _create_order(db_session, cust, OrderStatus.PENDING, pol="Ningbo", pod="New York", user_id=admin_user.id)

        resp = client.post(
            "/api/v1/orders/batch/query",
            json={"port_of_loading": "Shanghai"},
            headers={"Authorization": f"Bearer {admin_jwt}"},
        )

        assert resp.status_code == 200
        data = resp.json()
        assert data["total"] == 1

    def test_batch_query_empty_filter(self, client, db_session, admin_jwt, admin_user):
        self._clean(db_session)
        cust = _create_customer(db_session)
        _create_order(db_session, cust, OrderStatus.PENDING, user_id=admin_user.id)
        _create_order(db_session, cust, OrderStatus.BOOKING, user_id=admin_user.id)

        resp = client.post(
            "/api/v1/orders/batch/query",
            json={},
            headers={"Authorization": f"Bearer {admin_jwt}"},
        )

        assert resp.status_code == 200
        data = resp.json()
        assert data["total"] == 2
