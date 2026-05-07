# -*- coding: utf-8 -*-
"""Seed script - populates demo data for FreightFlow.

Usage:
    python seed.py          # full seed (customers, orders, invoices)
    python seed.py --clear  # delete all seed data first
"""
import argparse
import json
from datetime import datetime, date, timedelta
from app.database import SessionLocal, Base, engine
from app.models.tenant import Tenant, TenantStatus, TenantPlan
from app.models.user import User, UserRole
from app.models.customer import Customer, CustomerType, CustomerContact, FollowUpRecord, FollowUpType
from app.models.order import Order, OrderItem, OrderStatus, TransportMode, TradeTerm
from app.models.invoice import Invoice, InvoiceLine, InvoiceType, InvoiceStatus
from app.models.shipment import Shipment, ShipmentStatus, VesselSchedule
from app.models.charge_template import ChargeTemplate, ChargeCategory, ChargeUnit
from app.core.security import get_password_hash


def get_db():
    return SessionLocal()


def clear_all():
    """Drop and recreate all tables."""
    try:
        Base.metadata.drop_all(bind=engine)
        Base.metadata.create_all(bind=engine)
        print("[OK] All tables dropped and recreated")
    except Exception as e:
        print(f"[ERR] Clear failed: {e}")


def seed_tenant():
    db = get_db()
    try:
        tenant = db.query(Tenant).filter_by(slug="demo").first()
        if tenant:
            return tenant
        tenant = Tenant(
            name="演示物流",
            slug="demo",
            status=TenantStatus.ACTIVE,
            plan=TenantPlan.PRO,
            max_users=100,
            max_orders_per_month=None,
            contact_name="管理员",
            contact_email="admin@demo.com",
            contact_phone="13800000000",
        )
        db.add(tenant)
        db.commit()
        db.refresh(tenant)
        print(f"[OK] Tenant created: {tenant.name} (id={tenant.id})")
        return tenant
    except Exception as e:
        db.rollback()
        print(f"[ERR] Tenant seed failed: {e}")
        db.close()
        return None


def seed_users(tenant):
    db = get_db()
    try:
        for username, password, full_name, role in [
            ("admin", "admin123", "系统管理员", UserRole.SUPER_ADMIN),
            ("zhangsan", "password123", "张三", UserRole.ADMIN),
            ("lisi", "password123", "李四", UserRole.OPERATOR),
        ]:
            user = db.query(User).filter_by(username=username).first()
            if not user:
                user = User(
                    username=username,
                    hashed_password=get_password_hash(password),
                    full_name=full_name,
                    email=f"{username}@demo.com",
                    role=role,
                    is_active=True,
                    tenant_id=tenant.id,
                )
                db.add(user)
        db.commit()
        users = db.query(User).all()
        print(f"[OK] Users: {len(users)}")
        return {u.username: u for u in users}
    except Exception as e:
        db.rollback()
        print(f"[ERR] User seed failed: {e}")
        db.close()
        return {}


def seed_customers(tenant, users):
    db = get_db()
    try:
        customer_data = [
            {
                "name": "深圳华芯科技",
                "type": CustomerType.SHIPPER,
                "industry": "电子元器件",
                "country": "中国",
                "city": "深圳",
                "address": "深圳市南山区科技园南区A栋1201",
                "tax_number": "91440300MA5FXXXX",
                "credit_limit": 500000,
                "contacts": [
                    {"name": "王经理", "title": "采购总监", "phone": "13900001111", "email": "wang@huaxin.com", "wechat": "wang_pm", "is_primary": 1},
                    {"name": "小李", "title": "物流专员", "phone": "13900001112", "email": "li@huaxin.com"},
                ],
            },
            {
                "name": "上海明远贸易",
                "type": CustomerType.BOTH,
                "industry": "服装纺织",
                "country": "中国",
                "city": "上海",
                "address": "上海市浦东新区陆家嘴金融中心28楼",
                "tax_number": "91310000MA1KXXXX",
                "credit_limit": 300000,
                "contacts": [
                    {"name": "赵总", "title": "总经理", "phone": "13800002222", "email": "zhao@mingyuan.com", "is_primary": 1},
                ],
            },
            {
                "name": "广州永达制造",
                "type": CustomerType.SHIPPER,
                "industry": "机械设备",
                "country": "中国",
                "city": "广州",
                "address": "广州市白云区太和镇工业区8号",
                "tax_number": "91440100MA5CXXXX",
                "credit_limit": 200000,
                "contacts": [
                    {"name": "陈主管", "title": "出口部主管", "phone": "13700003333", "email": "chen@yongda.com"},
                ],
            },
            {
                "name": "杭州绿源食品",
                "type": CustomerType.SHIPPER,
                "industry": "食品饮料",
                "country": "中国",
                "city": "杭州",
                "address": "杭州市余杭区仓前街道文一西路1200号",
                "tax_number": "91330100MA28XXXX",
                "credit_limit": 150000,
                "contacts": [
                    {"name": "周经理", "title": "外贸经理", "phone": "13600004444", "email": "zhou@lvyuan.com"},
                ],
            },
            {
                "name": "宁波恒通物流",
                "type": CustomerType.BOTH,
                "industry": "物流服务",
                "country": "中国",
                "city": "宁波",
                "address": "宁波市北仑区新碶街道长江路168号",
                "tax_number": "91330200MA2CXXXX",
                "credit_limit": 400000,
                "contacts": [
                    {"name": "林总监", "title": "运营总监", "phone": "13500005555", "email": "lin@hengtong.com"},
                ],
            },
            {
                "name": "ABC Electronics Ltd.",
                "type": CustomerType.CONSIGNEE,
                "industry": "Electronics",
                "country": "USA",
                "city": "Los Angeles",
                "address": "1234 Harbor Blvd, Los Angeles, CA 90001",
                "credit_limit": 0,
                "contacts": [],
            },
            {
                "name": "EuroTech GmbH",
                "type": CustomerType.CONSIGNEE,
                "industry": "Machinery",
                "country": "Germany",
                "city": "Hamburg",
                "address": "Hafenstrasse 42, 20457 Hamburg",
                "credit_limit": 0,
                "contacts": [],
            },
        ]

        customers = []
        for cd in customer_data:
            cust = db.query(Customer).filter_by(name=cd["name"]).first()
            if not cust:
                cust = Customer(
                    name=cd["name"],
                    customer_type=cd["type"],
                    industry=cd["industry"],
                    country=cd["country"],
                    city=cd["city"],
                    address=cd["address"],
                    tax_number=cd.get("tax_number"),
                    credit_limit=cd["credit_limit"],
                    status="active",
                    tenant_id=tenant.id,
                )
                db.add(cust)
                db.flush()

                for ct in cd["contacts"]:
                    contact = CustomerContact(
                        customer_id=cust.id,
                        tenant_id=tenant.id,
                        name=ct["name"],
                        title=ct.get("title"),
                        phone=ct.get("phone"),
                        email=ct.get("email"),
                        wechat=ct.get("wechat"),
                        is_primary=ct.get("is_primary", 0),
                    )
                    db.add(contact)

                if cd["country"] == "中国" and cd["contacts"]:
                    fu = FollowUpRecord(
                        customer_id=cust.id,
                        tenant_id=tenant.id,
                        follow_up_type=FollowUpType.VISIT,
                        content="首次拜访，了解客户出口需求。主要出口电子元器件，月均2-3柜。",
                        created_by=users.get("zhangsan") and users["zhangsan"].id,
                    )
                    db.add(fu)

            customers.append(cust)
        db.commit()
        # Cache customer info before session closes to avoid detached instance errors
        result = [{"id": c.id, "name": c.name, "country": c.country} for c in customers]
        db.close()
        print(f"[OK] Customers: {len(result)}")
        return result
    except Exception as e:
        db.rollback()
        print(f"[ERR] Customer seed failed: {e}")
        import traceback; traceback.print_exc()
        db.close()
        return []


def seed_orders(tenant, users, customers):
    db = get_db()
    try:
        shipper_cn = [c for c in customers if c.get("country") == "中国"]
        consignee_foreign = [c for c in customers if c.get("country") != "中国"]

        order_templates = [
            {
                "order_no": "FF-2026-0001",
                "shipper_idx": 0, "consignee_idx": 0,
                "mode": TransportMode.SEA, "term": TradeTerm.FOB,
                "pol": "深圳/盐田", "pod": "Los Angeles", "delivery": "Los Angeles",
                "container_type": "40HQ", "container_count": 2,
                "weight": 18000, "volume": 68.0, "pieces": 240,
                "status": OrderStatus.IN_TRANSIT,
                "pickup_date": date(2026, 5, 1),
                "etd": datetime(2026, 5, 3, 14, 0),
                "eta": datetime(2026, 5, 18, 8, 0),
                "currency": "USD", "freight": 4200.0, "charges": 850.0,
                "items": [
                    {"description": "LED显示屏模块", "hs_code": "8531.20", "quantity": 120, "unit": "台", "weight_per_unit": 75, "volume_per_unit": 0.28, "package_type": "carton", "package_count": 120},
                    {"description": "电源适配器", "hs_code": "8504.40", "quantity": 120, "unit": "台", "weight_per_unit": 30, "volume_per_unit": 0.06, "package_type": "carton", "package_count": 120},
                ],
            },
            {
                "order_no": "FF-2026-0002",
                "shipper_idx": 1, "consignee_idx": 1,
                "mode": TransportMode.AIR, "term": TradeTerm.CIF,
                "pol": "上海浦东", "pod": "Frankfurt", "delivery": "Hamburg",
                "container_type": None, "container_count": 0,
                "weight": 800, "volume": 3.5, "pieces": 50,
                "status": OrderStatus.BOOKED,
                "pickup_date": date(2026, 5, 10),
                "etd": datetime(2026, 5, 11, 22, 0),
                "eta": datetime(2026, 5, 13, 6, 0),
                "currency": "USD", "freight": 3600.0, "charges": 420.0,
                "items": [
                    {"description": "冬季羽绒服", "hs_code": "6201.50", "quantity": 5000, "unit": "件", "weight_per_unit": 0.16, "volume_per_unit": 0.0007, "package_type": "bag", "package_count": 50},
                ],
            },
            {
                "order_no": "FF-2026-0003",
                "shipper_idx": 2, "consignee_idx": 0,
                "mode": TransportMode.SEA, "term": TradeTerm.CFR,
                "pol": "广州/南沙", "pod": "Long Beach", "delivery": "Dallas",
                "container_type": "20GP", "container_count": 1,
                "weight": 15000, "volume": 28.0, "pieces": 60,
                "status": OrderStatus.PENDING,
                "pickup_date": date(2026, 5, 15),
                "currency": "USD", "freight": 1800.0, "charges": 350.0,
                "items": [
                    {"description": "液压泵组", "hs_code": "8413.60", "quantity": 20, "unit": "台", "weight_per_unit": 250, "volume_per_unit": 0.4, "package_type": "wooden_case", "package_count": 20},
                    {"description": "配件包", "hs_code": "8431.49", "quantity": 40, "unit": "套", "weight_per_unit": 50, "volume_per_unit": 0.1, "package_type": "carton", "package_count": 40},
                ],
            },
            {
                "order_no": "FF-2026-0004",
                "shipper_idx": 3, "consignee_idx": 1,
                "mode": TransportMode.SEA, "term": TradeTerm.FOB,
                "pol": "宁波", "pod": "Hamburg", "delivery": "Berlin",
                "container_type": "40HQ", "container_count": 1,
                "weight": 22000, "volume": 65.0, "pieces": 300,
                "status": OrderStatus.CUSTOMS_DECLARED,
                "pickup_date": date(2026, 4, 28),
                "etd": datetime(2026, 5, 1, 10, 0),
                "eta": datetime(2026, 5, 20, 14, 0),
                "actual_departure": datetime(2026, 5, 1, 10, 30),
                "currency": "EUR", "freight": 2800.0, "charges": 560.0,
                "items": [
                    {"description": "有机绿茶", "hs_code": "0902.10", "quantity": 3000, "unit": "kg", "weight_per_unit": 1, "volume_per_unit": 0.02, "package_type": "carton", "package_count": 300},
                ],
            },
            {
                "order_no": "FF-2026-0005",
                "shipper_idx": 0, "consignee_idx": 0,
                "mode": TransportMode.SEA, "term": TradeTerm.DDP,
                "pol": "深圳/盐田", "pod": "Long Beach", "delivery": "New York",
                "container_type": "40HQ", "container_count": 3,
                "weight": 25000, "volume": 95.0, "pieces": 480,
                "status": OrderStatus.COMPLETED,
                "pickup_date": date(2026, 4, 1),
                "etd": datetime(2026, 4, 3, 8, 0),
                "eta": datetime(2026, 4, 17, 12, 0),
                "actual_departure": datetime(2026, 4, 3, 9, 0),
                "actual_arrival": datetime(2026, 4, 17, 14, 0),
                "currency": "USD", "freight": 6500.0, "charges": 1200.0,
                "items": [
                    {"description": "智能手表", "hs_code": "9102.21", "quantity": 4800, "unit": "台", "weight_per_unit": 0.05, "volume_per_unit": 0.002, "package_type": "carton", "package_count": 480},
                ],
            },
        ]

        orders = []
        for ot in order_templates:
            existing = db.query(Order).filter_by(order_no=ot["order_no"]).first()
            if existing:
                orders.append(existing)
                continue

            shipper = shipper_cn[ot["shipper_idx"]]
            consignee = consignee_foreign[ot["consignee_idx"]]

            order = Order(
                order_no=ot["order_no"],
                shipper_id=shipper["id"],
                consignee_id=consignee["id"],
                transport_mode=ot["mode"],
                trade_term=ot["term"],
                port_of_loading=ot["pol"],
                port_of_discharge=ot["pod"],
                place_of_delivery=ot.get("delivery"),
                container_type=ot.get("container_type"),
                container_count=ot["container_count"],
                total_weight=ot["weight"],
                total_volume=ot["volume"],
                piece_count=ot["pieces"],
                status=ot["status"],
                pickup_date=ot.get("pickup_date"),
                etd=ot.get("etd"),
                eta=ot.get("eta"),
                actual_departure=ot.get("actual_departure"),
                actual_arrival=ot.get("actual_arrival"),
                currency=ot["currency"],
                total_freight=ot["freight"],
                total_charges=ot["charges"],
                sales_person_id=users.get("zhangsan") and users["zhangsan"].id,
                operator_id=users.get("lisi") and users["lisi"].id,
                tenant_id=tenant.id,
            )
            db.add(order)
            db.flush()

            for item in ot["items"]:
                oi = OrderItem(
                    order_id=order.id,
                    description=item["description"],
                    hs_code=item.get("hs_code"),
                    quantity=item["quantity"],
                    unit=item["unit"],
                    weight_per_unit=item.get("weight_per_unit"),
                    volume_per_unit=item.get("volume_per_unit"),
                    package_type=item.get("package_type"),
                    package_count=item.get("package_count"),
                )
                db.add(oi)

        db.commit()
        orders = db.query(Order).all()
        print(f"[OK] Orders: {len(orders)}")
        return orders
    except Exception as e:
        db.rollback()
        print(f"[ERR] Order seed failed: {e}")
        import traceback; traceback.print_exc()
        db.close()
        return []


def seed_invoices(tenant, users, customers, orders):
    if not orders:
        print("[SKIP] No orders, skipping invoices")
        return
    db = get_db()
    try:
        invoice_templates = [
            {
                "invoice_no": "INV-2026-001",
                "type": InvoiceType.RECEIVABLE,
                "status": InvoiceStatus.ISSUED,
                "order_idx": 0, "customer_idx": 0,
                "currency": "USD",
                "subtotal": 4200.0, "tax_rate": 0.06, "tax_amount": 252.0, "total": 4452.0, "paid": 0,
                "invoice_date": date(2026, 5, 1), "due_date": date(2026, 5, 31),
                "lines": [
                    {"description": "海运费 (深圳到LA)", "category": "ocean_freight", "quantity": 2, "unit_price": 2100.0},
                    {"description": "码头操作费 THC", "category": "thc", "quantity": 2, "unit_price": 350.0},
                    {"description": "报关费", "category": "customs_clearance", "quantity": 1, "unit_price": 400.0},
                ],
            },
            {
                "invoice_no": "INV-2026-002",
                "type": InvoiceType.RECEIVABLE,
                "status": InvoiceStatus.PARTIALLY_PAID,
                "order_idx": 3, "customer_idx": 3,
                "currency": "EUR",
                "subtotal": 2800.0, "tax_rate": 0.06, "tax_amount": 168.0, "total": 2968.0, "paid": 1500.0,
                "invoice_date": date(2026, 4, 25), "due_date": date(2026, 5, 25),
                "lines": [
                    {"description": "海运费 (宁波到汉堡)", "category": "ocean_freight", "quantity": 1, "unit_price": 2800.0},
                ],
            },
            {
                "invoice_no": "INV-2026-003",
                "type": InvoiceType.RECEIVABLE,
                "status": InvoiceStatus.PAID,
                "order_idx": 4, "customer_idx": 0,
                "currency": "USD",
                "subtotal": 6500.0, "tax_rate": 0.06, "tax_amount": 390.0, "total": 6890.0, "paid": 6890.0,
                "invoice_date": date(2026, 4, 5), "due_date": date(2026, 5, 5),
                "lines": [
                    {"description": "海运费 (深圳到LB)", "category": "ocean_freight", "quantity": 3, "unit_price": 2166.67},
                    {"description": "文件费", "category": "documentation", "quantity": 3, "unit_price": 50.0},
                    {"description": "保险费", "category": "insurance", "quantity": 1, "unit_price": 320.0},
                ],
            },
            {
                "invoice_no": "INV-2026-004",
                "type": InvoiceType.PAYABLE,
                "status": InvoiceStatus.DRAFT,
                "order_idx": 1, "customer_idx": 4,
                "currency": "USD",
                "subtotal": 3600.0, "tax_rate": 0, "tax_amount": 0, "total": 3600.0, "paid": 0,
                "invoice_date": date(2026, 5, 5), "due_date": date(2026, 6, 4),
                "lines": [
                    {"description": "空运费 (上海到法兰克福)", "category": "air_freight", "quantity": 1, "unit_price": 3600.0},
                ],
            },
        ]

        for it in invoice_templates:
            existing = db.query(Invoice).filter_by(invoice_no=it["invoice_no"]).first()
            if existing:
                continue

            order = orders[it["order_idx"]] if it.get("order_idx") is not None else None
            customer = customers[it["customer_idx"]] if it.get("customer_idx") is not None else None

            inv = Invoice(
                invoice_no=it["invoice_no"],
                invoice_type=it["type"],
                status=it["status"],
                order_id=order.id if hasattr(order, 'id') else order.get("id") if order else None,
                customer_id=customer.get("id") if customer else None,
                currency=it["currency"],
                tax_rate=it["tax_rate"],
                subtotal=it["subtotal"],
                tax_amount=it["tax_amount"],
                total_amount=it["total"],
                paid_amount=it["paid"],
                invoice_date=it["invoice_date"],
                due_date=it["due_date"],
                created_by=users.get("zhangsan") and users["zhangsan"].id,
                tenant_id=tenant.id,
            )
            db.add(inv)
            db.flush()

            for line in it["lines"]:
                amount = line["quantity"] * line["unit_price"]
                il = InvoiceLine(
                    invoice_id=inv.id,
                    description=line["description"],
                    category=line.get("category"),
                    quantity=line["quantity"],
                    unit_price=line["unit_price"],
                    amount=amount,
                )
                db.add(il)

        db.commit()
        count = db.query(Invoice).count()
        print(f"[OK] Invoices: {count}")
    except Exception as e:
        db.rollback()
        print(f"[ERR] Invoice seed failed: {e}")
        import traceback; traceback.print_exc()
        db.close()


def seed_shipments(tenant, orders):
    db = get_db()
    try:
        schedules_data = [
            {
                "carrier": "Evergreen", "service": "AE2",
                "vessel_name": "EVER GIVEN", "voyage_no": "EG2605E",
                "port_of_loading": "深圳/盐田", "port_of_discharge": "Los Angeles",
                "departure_date": date(2026, 5, 3), "arrival_date": date(2026, 5, 18),
                "cut_off_date": datetime(2026, 5, 1, 16, 0), "si_cutoff": datetime(2026, 4, 29, 16, 0),
                "total_teu": 3000, "available_teu": 450, "status": "active",
            },
            {
                "carrier": "COSCO", "service": "CNX",
                "vessel_name": "COSCO SHIPPING UNIVERSE", "voyage_no": "CS2618W",
                "port_of_loading": "宁波", "port_of_discharge": "Hamburg",
                "departure_date": date(2026, 5, 1), "arrival_date": date(2026, 5, 20),
                "cut_off_date": datetime(2026, 4, 28, 16, 0), "si_cutoff": datetime(2026, 4, 26, 16, 0),
                "total_teu": 4000, "available_teu": 800, "status": "active",
            },
        ]
        schedules = []
        for sd in schedules_data:
            sched = VesselSchedule(**sd)
            db.add(sched)
            schedules.append(sched)
        db.flush()

        status_map = {
            OrderStatus.IN_TRANSIT: ShipmentStatus.DEPARTED,
            OrderStatus.LOADED: ShipmentStatus.LOADED,
            OrderStatus.ARRIVED: ShipmentStatus.ARRIVED,
            OrderStatus.COMPLETED: ShipmentStatus.COMPLETED,
            OrderStatus.CUSTOMS_DECLARED: ShipmentStatus.BOOKING_CONFIRMED,
        }

        for idx, order in enumerate(orders):
            if order.status not in status_map:
                continue
            existing = db.query(Shipment).filter_by(order_id=order.id).first()
            if existing:
                continue

            shipment_no = f"SHP-{order.order_no.replace('FF-','')}"
            events_list = []
            ship_status = status_map[order.status]

            if order.etd:
                events_list.append({"time": order.etd.isoformat(), "location": order.port_of_loading or "", "event": "已装船"})
            if order.actual_departure:
                events_list.append({"time": order.actual_departure.isoformat(), "location": order.port_of_loading or "", "event": "船舶离港"})
            if order.actual_arrival:
                events_list.append({"time": order.actual_arrival.isoformat(), "location": order.port_of_discharge or "", "event": "船舶到港"})

            shipment = Shipment(
                shipment_no=shipment_no,
                order_id=order.id,
                schedule_id=schedules[idx % len(schedules)].id if schedules else None,
                container_no=f"TCNU{12345 + order.id}1" if order.container_type else None,
                seal_no=f"SL-{order.id:04d}",
                status=ship_status,
                booking_confirmed_at=order.pickup_date and datetime.combine(order.pickup_date, datetime.min.time()),
                loaded_at=order.etd,
                departed_at=order.actual_departure or order.etd,
                arrived_at=order.actual_arrival,
                tracking_events=json.dumps(events_list, ensure_ascii=False) if events_list else None,
                tenant_id=tenant.id,
            )
            db.add(shipment)

        db.commit()
        count = db.query(Shipment).count()
        sched_count = db.query(VesselSchedule).count()
        print(f"[OK] Shipments: {count}, Vessel schedules: {sched_count}")
    except Exception as e:
        db.rollback()
        print(f"[ERR] Shipment seed failed: {e}")
        import traceback; traceback.print_exc()
        db.close()


def seed_charge_templates(tenant):
    db = get_db()
    try:
        templates = [
            {"name": "海运费-美西", "category": ChargeCategory.OCEAN_FREIGHT, "unit": ChargeUnit.PER_CONTAINER, "unit_price": 2100.0, "currency": "USD", "transport_mode": "sea", "origin_port": "深圳/盐田", "destination_port": "Los Angeles", "invoice_type": "receivable"},
            {"name": "海运费-欧洲", "category": ChargeCategory.OCEAN_FREIGHT, "unit": ChargeUnit.PER_CONTAINER, "unit_price": 2800.0, "currency": "USD", "transport_mode": "sea", "origin_port": "宁波", "destination_port": "Hamburg", "invoice_type": "receivable"},
            {"name": "空运费(/kg)", "category": ChargeCategory.AIR_FREIGHT, "unit": ChargeUnit.PER_TON, "unit_price": 4.5, "currency": "USD", "transport_mode": "air", "invoice_type": "receivable"},
            {"name": "THC-出口", "category": ChargeCategory.THC, "unit": ChargeUnit.PER_CONTAINER, "unit_price": 350.0, "currency": "USD", "transport_mode": "sea", "invoice_type": "receivable"},
            {"name": "报关费", "category": ChargeCategory.CUSTOMS_CLEARANCE, "unit": ChargeUnit.FLAT, "unit_price": 400.0, "currency": "CNY", "invoice_type": "receivable"},
            {"name": "文件费", "category": ChargeCategory.DOCUMENTATION, "unit": ChargeUnit.FLAT, "unit_price": 50.0, "currency": "USD", "invoice_type": "receivable"},
            {"name": "拖车费(深圳)", "category": ChargeCategory.PICKUP_DELIVERY, "unit": ChargeUnit.FLAT, "unit_price": 800.0, "currency": "CNY", "transport_mode": "truck", "origin_port": "深圳", "invoice_type": "receivable"},
            {"name": "仓储费/天", "category": ChargeCategory.WAREHOUSE, "unit": ChargeUnit.PER_CBM, "unit_price": 15.0, "currency": "USD", "invoice_type": "payable"},
        ]

        for t in templates:
            existing = db.query(ChargeTemplate).filter_by(name=t["name"]).first()
            if not existing:
                ct = ChargeTemplate(**t, tenant_id=tenant.id)
                db.add(ct)

        db.commit()
        count = db.query(ChargeTemplate).count()
        print(f"[OK] Charge templates: {count}")
    except Exception as e:
        db.rollback()
        print(f"[ERR] Charge template seed failed: {e}")
        import traceback; traceback.print_exc()
        db.close()


def main():
    parser = argparse.ArgumentParser(description="Seed demo data for FreightFlow")
    parser.add_argument("--clear", action="store_true", help="Clear all data first")
    args = parser.parse_args()

    if args.clear:
        clear_all()

    tenant = seed_tenant()
    if not tenant:
        print("[ERR] Cannot continue without tenant")
        return

    users = seed_users(tenant)
    if not users:
        print("[ERR] Cannot continue without users")
        return

    customers = seed_customers(tenant, users)
    orders = seed_orders(tenant, users, customers)
    seed_invoices(tenant, users, customers, orders)
    seed_shipments(tenant, orders)
    seed_charge_templates(tenant)

    print("")
    print("=== Seed complete! ===")
    print("   Login: admin / admin123")
    print("   Or:   zhangsan / password123")
    print("   Or:   lisi / password123")


if __name__ == "__main__":
    main()
