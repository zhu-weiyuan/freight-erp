"""Service layer + utils tests."""
from datetime import date


def test_order_service_transition(db_session, admin_user):
    from app.models.order import Order, OrderStatus
    from app.services.order_service import OrderService

    order = Order(
        order_no="FF20260505TEST",
        transport_mode="sea",
        status=OrderStatus.PENDING,
        port_of_loading="Shanghai",
        port_of_discharge="Tokyo",
        sales_person_id=admin_user.id,
    )
    db_session.add(order)
    db_session.commit()

    service = OrderService(db_session)
    result = service.transition_status(order.id, OrderStatus.BOOKING, admin_user.id)
    assert result.status == OrderStatus.BOOKING


def test_order_service_invalid_transition(db_session, admin_user):
    from app.models.order import Order, OrderStatus
    from app.services.order_service import OrderService

    order = Order(
        order_no="FF20260505TEST2",
        transport_mode="sea",
        status=OrderStatus.PENDING,
        port_of_loading="Shanghai",
        port_of_discharge="Tokyo",
        sales_person_id=admin_user.id,
    )
    db_session.add(order)
    db_session.commit()

    service = OrderService(db_session)
    try:
        service.transition_status(order.id, OrderStatus.COMPLETED, admin_user.id)
        assert False, "Should have raised ValueError"
    except ValueError:
        pass  # Expected


def test_customer_service_search(db_session):
    from app.models.customer import Customer
    from app.services.customer_service import CustomerService

    cust = Customer(
        name="Test Corp",
        customer_type="both",
    )
    db_session.add(cust)
    db_session.commit()

    service = CustomerService(db_session)
    results, total = service.search_customers("Test")
    assert len(results) >= 1
    assert total >= 1


def test_customer_service_create(db_session):
    from app.services.customer_service import CustomerService

    service = CustomerService(db_session)
    cust = service.create_customer({"name": "Created Corp", "customer_type": "shipper"})
    assert cust.name == "Created Corp"


def test_customer_service_update(db_session):
    from app.services.customer_service import CustomerService

    service = CustomerService(db_session)
    cust = service.create_customer({"name": "Update Corp", "customer_type": "consignee"})
    result = service.update_customer(cust.id, {"name": "Updated Corp"})
    assert result.name == "Updated Corp"


def test_customer_service_soft_delete(db_session):
    from app.services.customer_service import CustomerService

    service = CustomerService(db_session)
    cust = service.create_customer({"name": "Delete Corp", "customer_type": "both"})
    result = service.soft_delete(cust.id)
    assert result is True
    deleted = service.get_customer(cust.id)
    assert deleted.status == "deleted"


def test_order_service_create(db_session, admin_user):
    from app.services.order_service import OrderService

    service = OrderService(db_session)
    order = service.create_order(
        data={"transport_mode": "sea", "port_of_loading": "Shanghai", "port_of_discharge": "Tokyo"},
        items=[{"description": "Test item", "quantity": 1, "declared_value": 100}],
        sales_person_id=admin_user.id,
    )
    assert order.order_no.startswith("FF")


def test_invoice_service_create(db_session, admin_user):
    from app.models.invoice import InvoiceType
    from app.services.invoice_service import InvoiceService

    service = InvoiceService(db_session)
    invoice = service.create_invoice(
        data={"invoice_type": InvoiceType.RECEIVABLE, "currency": "USD", "tax_rate": 0.13},
        lines=[{"description": "海运费", "quantity": 1, "unit_price": 5000}],
        created_by=admin_user.id,
    )
    assert invoice.invoice_no.startswith("AR")
    assert invoice.subtotal == 5000


def test_invoice_service_record_payment(db_session, admin_user):
    from app.models.invoice import InvoiceType, InvoiceStatus
    from app.services.invoice_service import InvoiceService

    service = InvoiceService(db_session)
    invoice = service.create_invoice(
        data={"invoice_type": InvoiceType.RECEIVABLE, "currency": "USD", "tax_rate": 0},
        lines=[{"description": "test", "quantity": 1, "unit_price": 100}],
        created_by=admin_user.id,
    )

    result = service.record_payment(invoice.id, 50)
    assert result.paid_amount == 50
    assert result.status == InvoiceStatus.PARTIALLY_PAID


def test_invoice_service_full_payment(db_session, admin_user):
    from app.models.invoice import InvoiceType, InvoiceStatus
    from app.services.invoice_service import InvoiceService

    service = InvoiceService(db_session)
    invoice = service.create_invoice(
        data={"invoice_type": InvoiceType.RECEIVABLE, "currency": "USD", "tax_rate": 0},
        lines=[{"description": "test", "quantity": 1, "unit_price": 100}],
        created_by=admin_user.id,
    )

    result = service.record_payment(invoice.id, 100)
    assert result.status == InvoiceStatus.PAID


def test_shipment_service_update_tracking(db_session):
    from app.models.shipment import Shipment, ShipmentStatus
    from app.services.shipment_service import ShipmentService

    shipment = Shipment(
        shipment_no="SH20260505TEST",
        order_id=1,
        status=ShipmentStatus.SCHEDULED,
    )
    db_session.add(shipment)
    db_session.commit()

    service = ShipmentService(db_session)
    result = service.update_tracking(shipment.id, ShipmentStatus.BOOKING_CONFIRMED)
    assert result.status == ShipmentStatus.BOOKING_CONFIRMED


def test_currency_convert():
    from app.utils.currency import convert
    # Test same currency
    result = convert(100, "USD", "USD")
    assert result == 100.0
    # Test USD to CNY
    result = convert(100, "USD", "CNY")
    assert abs(result - 724.0) < 1.0


def test_currency_supported():
    from app.utils.currency import supported_currencies
    currencies = supported_currencies()
    assert "USD" in currencies
    assert "CNY" in currencies
    assert len(currencies) >= 5


def test_validate_email():
    from app.utils.validators import validate_email
    assert validate_email("test@example.com") is True
    assert validate_email("invalid") is False


def test_report_model(db_session):
    from app.models.report import Report, ReportType

    report = Report(
        report_type=ReportType.MONTHLY_SUMMARY,
        start_date=date(2026, 5, 1),
        end_date=date(2026, 5, 31),
        data_json='{"revenue": 1000}',
    )
    db_session.add(report)
    db_session.commit()
    assert report.id is not None
