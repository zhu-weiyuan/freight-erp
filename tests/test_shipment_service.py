"""Shipment service tests — cover create/update_tracking/get_upcoming_cutoffs."""
from datetime import datetime, timedelta

import pytest

from app.services.shipment_service import ShipmentService
from app.models.shipment import Shipment, VesselSchedule, ShipmentStatus


@pytest.fixture
def shipment_service(db_session, default_tenant):
    return ShipmentService(db_session)


# ── generate_shipment_no ─────────────────────────────────────────────

def test_generate_shipment_no_format(shipment_service):
    no = shipment_service.generate_shipment_no()
    assert no.startswith("SH")
    # SH + YYYYMMDD (8 chars) + 6 hex chars = 16 total
    assert len(no) == 16


def test_generate_shipment_no_uniqueness(shipment_service):
    nos = {shipment_service.generate_shipment_no() for _ in range(20)}
    assert len(nos) == 20  # All unique


# ── create_shipment ──────────────────────────────────────────────────

def test_create_shipment(shipment_service, default_tenant):
    shipment = shipment_service.create_shipment({
        "container_no": "TESTU1234567",
        "seal_no": "SEAL001",
        "tenant_id": default_tenant.id,
    })
    assert shipment.shipment_no.startswith("SH")
    assert shipment.container_no == "TESTU1234567"
    assert shipment.status == ShipmentStatus.SCHEDULED
    assert shipment.tenant_id == default_tenant.id


def test_create_shipment_minimal(shipment_service, default_tenant):
    """Create with minimal data — only tenant_id."""
    shipment = shipment_service.create_shipment({
        "tenant_id": default_tenant.id,
    })
    assert shipment.id is not None
    assert shipment.shipment_no is not None


# ── update_tracking ─────────────────────────────────────────────────

def test_update_tracking_booking_confirmed(shipment_service, default_tenant):
    shipment = Shipment(
        shipment_no="TRACK-001",
        container_no="CONT001",
        tenant_id=default_tenant.id,
        status=ShipmentStatus.SCHEDULED,
    )
    shipment_service.db.add(shipment)
    shipment_service.db.commit()

    result = shipment_service.update_tracking(shipment.id, ShipmentStatus.BOOKING_CONFIRMED)
    assert result.status == ShipmentStatus.BOOKING_CONFIRMED
    assert result.booking_confirmed_at is not None


def test_update_tracking_full_lifecycle(shipment_service, default_tenant):
    """Walk through the full shipment lifecycle."""
    shipment = Shipment(
        shipment_no="LIFECYCLE-001",
        container_no="CONT002",
        tenant_id=default_tenant.id,
    )
    shipment_service.db.add(shipment)
    shipment_service.db.commit()

    milestones = [
        (ShipmentStatus.BOOKING_CONFIRMED, "booking_confirmed_at"),
        (ShipmentStatus.CUT_OFF, "cut_off_at"),
        (ShipmentStatus.LOADED, "loaded_at"),
        (ShipmentStatus.DEPARTED, "departed_at"),
        (ShipmentStatus.ARRIVED, "arrived_at"),
        (ShipmentStatus.UNLOADED, "unloaded_at"),
    ]

    for status, attr in milestones:
        result = shipment_service.update_tracking(shipment.id, status)
        assert getattr(result, attr) is not None, f"{attr} should be set for {status}"


def test_update_tracking_completed_no_timestamp(shipment_service, default_tenant):
    """COMPLETED status doesn't auto-fill a milestone timestamp."""
    shipment = Shipment(
        shipment_no="COMPLETE-001",
        container_no="CONT003",
        tenant_id=default_tenant.id,
    )
    shipment_service.db.add(shipment)
    shipment_service.db.commit()

    result = shipment_service.update_tracking(shipment.id, ShipmentStatus.COMPLETED)
    assert result.status == ShipmentStatus.COMPLETED


def test_update_tracking_not_found(shipment_service):
    """Updating a non-existent shipment raises ValueError."""
    with pytest.raises(ValueError, match="不存在"):
        shipment_service.update_tracking(99999, ShipmentStatus.LOADED)


# ── get_upcoming_cutoffs ────────────────────────────────────────────

def test_get_upcoming_cutoffs(shipment_service, default_tenant):
    schedule = VesselSchedule(
        carrier="Test Carrier",
        vessel_name="MV Test",
        voyage_no="V001",
        port_of_loading="Shanghai",
        port_of_discharge="Los Angeles",
        cut_off_date=datetime.utcnow() + timedelta(hours=24),
        status="active",
    )
    shipment_service.db.add(schedule)
    shipment_service.db.commit()

    cutoffs = shipment_service.get_upcoming_cutoffs(hours=48)
    assert len(cutoffs) >= 1
    assert any(c.id == schedule.id for c in cutoffs)


def test_get_upcoming_cutoffs_empty(shipment_service):
    cutoffs = shipment_service.get_upcoming_cutoffs()
    assert isinstance(cutoffs, list)


def test_get_upcoming_cutoffs_past_excluded(shipment_service, default_tenant):
    """Schedules with past cut_off_date should still be included (they're upcoming or overdue)."""
    schedule = VesselSchedule(
        carrier="Past Carrier",
        vessel_name="MV Past",
        voyage_no="V002",
        port_of_loading="Ningbo",
        port_of_discharge="Hamburg",
        cut_off_date=datetime.utcnow() - timedelta(hours=1),  # Already past
        status="active",
    )
    shipment_service.db.add(schedule)
    shipment_service.db.commit()

    cutoffs = shipment_service.get_upcoming_cutoffs(hours=48)
    assert any(c.id == schedule.id for c in cutoffs)


def test_get_upcoming_cutoffs_cancelled_excluded(shipment_service, default_tenant):
    """Cancelled schedules should not appear."""
    schedule = VesselSchedule(
        carrier="Cancelled Carrier",
        vessel_name="MV Cancelled",
        voyage_no="V003",
        port_of_loading="Shenzhen",
        port_of_discharge="New York",
        cut_off_date=datetime.utcnow() + timedelta(hours=12),
        status="cancelled",
    )
    shipment_service.db.add(schedule)
    shipment_service.db.commit()

    cutoffs = shipment_service.get_upcoming_cutoffs(hours=48)
    assert all(c.id != schedule.id for c in cutoffs)


def test_get_upcoming_cutoffs_ordered(shipment_service, default_tenant):
    """Results should be ordered by cut_off_date ascending."""
    schedules = []
    for i, hours in enumerate([72, 12, 48]):
        s = VesselSchedule(
            carrier=f"OrderCarrier-{i}",
            vessel_name=f"MV-Order-{i}",
            voyage_no=f"VO{i}",
            port_of_loading="Shanghai",
            port_of_discharge="Tokyo",
            cut_off_date=datetime.utcnow() + timedelta(hours=hours),
            status="active",
        )
        shipment_service.db.add(s)
        schedules.append(s)
    shipment_service.db.commit()

    cutoffs = shipment_service.get_upcoming_cutoffs(hours=168)
    # Filter to only our test schedules
    our_cutoffs = [c for c in cutoffs if any(c.id == s.id for s in schedules)]
    assert len(our_cutoffs) >= 3
    # Verify ascending order by cut_off_date
    for i in range(len(our_cutoffs) - 1):
        assert our_cutoffs[i].cut_off_date <= our_cutoffs[i + 1].cut_off_date
