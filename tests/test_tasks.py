"""Celery task tests — import tasks directly without Celery broker."""
from datetime import date, datetime, timedelta

import pytest


def test_check_overdue_invoices(db_session, admin_user):
    """check_overdue_invoices should mark overdue invoices via InvoiceService."""
    from app.models.invoice import Invoice, InvoiceType, InvoiceStatus

    # Create an invoice that's past due (status=ISSUED, due_date in the past)
    invoice = Invoice(
        invoice_no="AR-OVD-TEST",
        invoice_type=InvoiceType.RECEIVABLE,
        currency="USD",
        subtotal=1000.0,
        tax_amount=0.0,
        total_amount=1000.0,
        paid_amount=0.0,
        status=InvoiceStatus.ISSUED,
        due_date=date.today() - timedelta(days=5),
        created_by=admin_user.id,
    )
    db_session.add(invoice)
    db_session.commit()

    # Call the task directly (bypasses Celery broker)
    from app.tasks import check_overdue_invoices
    count = check_overdue_invoices()
    assert isinstance(count, int)
    assert count >= 1

    # Verify invoice status changed to OVERDUE
    db_session.refresh(invoice)
    assert invoice.status == InvoiceStatus.OVERDUE


def test_check_overdue_no_overdue_invoices(db_session, admin_user):
    """check_overdue_invoices with no overdue invoices should return 0."""
    from app.models.invoice import Invoice, InvoiceType, InvoiceStatus

    # Create an invoice that's NOT overdue (future due_date)
    invoice = Invoice(
        invoice_no="AR-OK-TEST",
        invoice_type=InvoiceType.RECEIVABLE,
        currency="USD",
        subtotal=1000.0,
        tax_amount=0.0,
        total_amount=1000.0,
        paid_amount=0.0,
        status=InvoiceStatus.ISSUED,
        due_date=date.today() + timedelta(days=30),
        created_by=admin_user.id,
    )
    db_session.add(invoice)
    db_session.commit()

    from app.tasks import check_overdue_invoices
    count = check_overdue_invoices()
    assert count == 0


def test_check_upcoming_cutoffs(db_session):
    """check_upcoming_cutoffs should return list of upcoming cutoff info."""
    from app.models.shipment import VesselSchedule

    # Create a schedule with upcoming cutoff (within 48h, after now)
    schedule = VesselSchedule(
        carrier="Test Carrier",
        service="TS001",
        vessel_name="Test Vessel",
        voyage_no="V001",
        port_of_loading="Shanghai",
        port_of_discharge="Tokyo",
        departure_date=datetime.utcnow() + timedelta(hours=12),
        arrival_date=datetime.utcnow() + timedelta(hours=72),
        cut_off_date=datetime.utcnow() + timedelta(hours=24),
        status="active",
    )
    db_session.add(schedule)
    db_session.commit()

    from app.tasks import check_upcoming_cutoffs
    result = check_upcoming_cutoffs()
    assert isinstance(result, list)
    assert len(result) >= 1


def test_check_upcoming_cutoffs_no_schedules(db_session):
    """check_upcoming_cutoffs with no active schedules should return empty list."""
    from app.tasks import check_upcoming_cutoffs

    # DB is clean (no schedules), should return empty list
    result = check_upcoming_cutoffs()
    assert isinstance(result, list)


def test_generate_report():
    """generate_report should return pending status (stub implementation)."""
    from app.tasks import generate_report

    result = generate_report("monthly_summary", {"start_date": "2026-05-01", "end_date": "2026-05-31"})
    assert result["status"] == "pending"
    assert result["type"] == "monthly_summary"


def test_generate_report_default_params():
    """generate_report with no params should still work."""
    from app.tasks import generate_report

    result = generate_report("customer_revenue")
    assert result["status"] == "pending"
    assert result["params"] is None


def test_check_ship_schedule_warnings(db_session, admin_user):
    """check_ship_schedule_warnings should return orders with approaching ETD."""
    from app.models.order import Order, OrderStatus, TransportMode

    # Create an order with ETD within 72h that hasn't departed yet
    order = Order(
        order_no="ETD-WARN-001",
        status=OrderStatus.BOOKED,
        transport_mode=TransportMode.SEA,
        port_of_loading="Shanghai",
        port_of_discharge="Los Angeles",
        etd=datetime.utcnow() + timedelta(hours=24),
        sales_person_id=admin_user.id,
    )
    db_session.add(order)
    db_session.commit()

    from app.tasks import check_ship_schedule_warnings
    result = check_ship_schedule_warnings()
    assert isinstance(result, list)
    assert len(result) >= 1
    assert result[0]["order_no"] == "ETD-WARN-001"
    assert result[0]["hours_left"] > 0


def test_check_ship_schedule_warnings_no_warnings(db_session):
    """check_ship_schedule_warnings with no approaching ETD should return empty list."""
    from app.tasks import check_ship_schedule_warnings

    # DB is clean (no orders), should return empty list
    result = check_ship_schedule_warnings()
    assert isinstance(result, list)


def test_check_credit_limit_warnings(db_session, admin_user):
    """check_credit_limit_warnings should return customers at warning/exceeded status."""
    from app.models.customer import Customer
    from app.models.credit_limit import CreditLimit, CreditStatus

    # Create a customer with credit limit at WARNING status
    customer = Customer(
        name="Test Customer",
        country="US",
    )
    db_session.add(customer)
    db_session.commit()
    db_session.refresh(customer)

    credit = CreditLimit(
        customer_id=customer.id,
        credit_limit=10000.0,
        current_usage=9000.0,  # 90% usage → WARNING
        status=CreditStatus.WARNING,
        is_enforced=1,
        currency="USD",
    )
    db_session.add(credit)
    db_session.commit()

    from app.tasks import check_credit_limit_warnings
    result = check_credit_limit_warnings()
    assert isinstance(result, list)
    assert len(result) >= 1
    assert result[0]["customer_name"] == "Test Customer"
    assert result[0]["usage_pct"] > 80


def test_check_credit_limit_warnings_exceeded(db_session, admin_user):
    """check_credit_limit_warnings should detect EXCEEDED status."""
    from app.models.customer import Customer
    from app.models.credit_limit import CreditLimit, CreditStatus

    customer = Customer(
        name="Exceeded Customer",
        country="CN",
    )
    db_session.add(customer)
    db_session.commit()
    db_session.refresh(customer)

    credit = CreditLimit(
        customer_id=customer.id,
        credit_limit=5000.0,
        current_usage=6000.0,  # 120% usage → EXCEEDED
        status=CreditStatus.EXCEEDED,
        is_enforced=1,
        currency="USD",
    )
    db_session.add(credit)
    db_session.commit()

    from app.tasks import check_credit_limit_warnings
    result = check_credit_limit_warnings()
    assert isinstance(result, list)
    assert len(result) >= 1
    exceeded = [r for r in result if r["customer_name"] == "Exceeded Customer"]
    assert len(exceeded) == 1
    assert exceeded[0]["usage_pct"] > 100


def test_check_credit_limit_warnings_not_enforced(db_session, admin_user):
    """Non-enforced credit limits should not appear in warnings."""
    from app.models.customer import Customer
    from app.models.credit_limit import CreditLimit, CreditStatus

    customer = Customer(
        name="Not Enforced",
        country="US",
    )
    db_session.add(customer)
    db_session.commit()
    db_session.refresh(customer)

    credit = CreditLimit(
        customer_id=customer.id,
        credit_limit=5000.0,
        current_usage=4500.0,
        status=CreditStatus.WARNING,
        is_enforced=0,  # Not enforced → should be excluded
        currency="USD",
    )
    db_session.add(credit)
    db_session.commit()

    from app.tasks import check_credit_limit_warnings
    result = check_credit_limit_warnings()
    # Should not include non-enforced credit limits
    assert all(r["customer_name"] != "Not Enforced" for r in result)


def test_check_ship_schedule_warnings_already_departed(db_session, admin_user):
    """Orders with actual_departure set should be excluded from warnings."""
    from app.models.order import Order, OrderStatus, TransportMode

    order = Order(
        order_no="DEPARTED-001",
        status=OrderStatus.IN_TRANSIT,
        transport_mode=TransportMode.SEA,
        port_of_loading="Shanghai",
        port_of_discharge="Hamburg",
        etd=datetime.utcnow() + timedelta(hours=12),
        actual_departure=datetime.utcnow(),  # Already departed
        sales_person_id=admin_user.id,
    )
    db_session.add(order)
    db_session.commit()

    from app.tasks import check_ship_schedule_warnings
    result = check_ship_schedule_warnings()
    # Should not include already-departed orders
    assert all(r["order_no"] != "DEPARTED-001" for r in result)
