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
