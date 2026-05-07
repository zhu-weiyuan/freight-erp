"""Notification system tests — sync wrappers and best-effort delivery."""
import pytest


def test_fire_and_forget_no_running_loop():
    """_fire_and_forget should work when called from sync context (no event loop)."""
    import asyncio
    from app.core.notifications import _fire_and_forget

    called = []

    async def dummy():
        called.append(1)

    # Should not raise even without a running loop
    _fire_and_forget(dummy())
    assert len(called) == 1


def test_fire_and_forget_swallows_errors():
    """_fire_and_forget should swallow errors silently."""
    import asyncio
    from app.core.notifications import _fire_and_forget

    async def failing():
        raise ValueError("boom")

    # Should not raise
    _fire_and_forget(failing())


def test_notify_order_status_changed_sync():
    """Sync notification wrapper for order status change should not raise."""
    from app.core.notifications import notify_order_status_changed_sync
    # No WebSocket connections active — should silently succeed
    notify_order_status_changed_sync("FF001", "pending", "booking", user_id=1)


def test_notify_invoice_created_sync():
    """Sync notification wrapper for invoice creation should not raise."""
    from app.core.notifications import notify_invoice_created_sync
    notify_invoice_created_sync("AR001", 1500.0, "USD")


def test_notify_ship_schedule_warning_sync():
    """Sync notification wrapper for ship schedule warning should not raise."""
    from app.core.notifications import notify_ship_schedule_warning_sync
    notify_ship_schedule_warning_sync("FF001", "2026-05-08T10:00:00", 24)


def test_notify_cutoff_warning_sync():
    """Sync notification wrapper for cutoff warning should not raise."""
    from app.core.notifications import notify_cutoff_warning_sync
    notify_cutoff_warning_sync("FF001", "2026-05-08T18:00:00", "EVER GIVEN/001W")


def test_notify_overdue_invoice_sync():
    """Sync notification wrapper for overdue invoice should not raise."""
    from app.core.notifications import notify_overdue_invoice_sync
    notify_overdue_invoice_sync("AR001", 5000.0, "USD", days_overdue=14)


def test_notify_credit_warning_sync():
    """Sync notification wrapper for credit warning should not raise."""
    from app.core.notifications import notify_credit_warning_sync
    notify_credit_warning_sync("Acme Corp", 95.0, 100000.0, "USD")


def test_notify_document_generated_sync():
    """Sync notification wrapper for document generation should not raise."""
    from app.core.notifications import notify_document_generated_sync
    notify_document_generated_sync("BL-001", "bill_of_lading")


def test_notify_shipment_updated_sync():
    """Sync notification wrapper for shipment update should not raise."""
    from app.core.notifications import notify_shipment_updated_sync
    notify_shipment_updated_sync("SH-001", "Container loaded on vessel")
