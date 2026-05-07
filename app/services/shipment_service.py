"""货运跟踪业务逻辑。"""
import uuid
from datetime import datetime
from sqlalchemy.orm import Session

from ..core.tenant import tenant_aware_query, inject_tenant_on_create
from ..models.shipment import Shipment, VesselSchedule, ShipmentStatus


class ShipmentService:
    def __init__(self, db: Session):
        self.db = db

    def generate_shipment_no(self) -> str:
        date_str = datetime.utcnow().strftime("%Y%m%d")
        rand_str = uuid.uuid4().hex[:6].upper()
        return f"SH{date_str}{rand_str}"

    def create_shipment(self, data: dict) -> Shipment:
        shipment_no = self.generate_shipment_no()
        shipment = Shipment(shipment_no=shipment_no, **data)
        inject_tenant_on_create(shipment)
        self.db.add(shipment)
        self.db.commit()
        self.db.refresh(shipment)
        return shipment

    def update_tracking(self, shipment_id: int, new_status: ShipmentStatus) -> Shipment:
        """Update shipment tracking status with milestone timestamps."""
        shipment = (
            tenant_aware_query(self.db, Shipment)
            .filter(Shipment.id == shipment_id)
            .first()
        )
        if not shipment:
            raise ValueError(f"货运记录 {shipment_id} 不存在")

        shipment.status = new_status
        now = datetime.utcnow()

        # Auto-fill milestone timestamps
        status_map = {
            ShipmentStatus.BOOKING_CONFIRMED: "booking_confirmed_at",
            ShipmentStatus.CUT_OFF: "cut_off_at",
            ShipmentStatus.LOADED: "loaded_at",
            ShipmentStatus.DEPARTED: "departed_at",
            ShipmentStatus.ARRIVED: "arrived_at",
            ShipmentStatus.UNLOADED: "unloaded_at",
        }
        if new_status in status_map:
            setattr(shipment, status_map[new_status], now)

        self.db.commit()
        self.db.refresh(shipment)
        return shipment

    def get_upcoming_cutoffs(self, hours: int = 48) -> list[VesselSchedule]:
        """Get vessel schedules with upcoming cut-off times."""
        from datetime import timedelta
        cutoff = datetime.utcnow() + timedelta(hours=hours)
        return (
            tenant_aware_query(self.db, VesselSchedule)
            .filter(
                VesselSchedule.status == "active",
                VesselSchedule.cut_off_date != None,
                VesselSchedule.cut_off_date <= cutoff,
            )
            .order_by(VesselSchedule.cut_off_date.asc())
            .all()
        )
