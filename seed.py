"""数据库种子脚本：创建初始管理员用户 + 示例数据。"""
import sys
import os

sys.path.insert(0, os.path.dirname(__file__))

from app.database import engine, SessionLocal, init_db
from app.models import (
    User, UserRole, Customer, CustomerContact, CustomerType,
    Order, OrderItem, OrderStatus, TransportMode, TradeTerm,
    Invoice, InvoiceLine, InvoiceType, InvoiceStatus,
)
from app.core.security import get_password_hash
from datetime import date


def seed():
    """Create initial data."""
    init_db()
    db = SessionLocal()

    try:
        # Check if already seeded
        if db.query(User).filter(User.username == "admin").first():
            print("[seed] Already seeded, skipping.")
            return

        # 1. Create admin user
        admin = User(
            username="admin",
            email="admin@freightflow.com",
            hashed_password=get_password_hash("admin123"),
            full_name="系统管理员",
            role=UserRole.SUPER_ADMIN,
            department="IT",
            is_active=True,
        )
        db.add(admin)

        # 2. Create demo users
        demo_users = [
            User(
                username="sales01", email="sales@freightflow.com",
                hashed_password=get_password_hash("password123"),
                full_name="张三", role=UserRole.SALES, department="sales",
            ),
            User(
                username="operator01", email="operator@freightflow.com",
                hashed_password=get_password_hash("password123"),
                full_name="李四", role=UserRole.OPERATOR, department="operations",
            ),
            User(
                username="finance01", email="finance@freightflow.com",
                hashed_password=get_password_hash("password123"),
                full_name="王五", role=UserRole.FINANCE, department="finance",
            ),
        ]
        for u in demo_users:
            db.add(u)
        db.flush()

        # 3. Create demo customers
        customers = [
            Customer(
                name="上海国际贸易公司", customer_type=CustomerType.BOTH,
                industry="进出口贸易", country="中国", city="上海",
                address="上海市浦东新区陆家嘴金融中心", status="active",
                credit_limit=500000,
            ),
            Customer(
                name="深圳科技有限公司", customer_type=CustomerType.SHIPPER,
                industry="电子科技", country="中国", city="深圳",
                address="深圳市南山区科技园", status="active",
                credit_limit=300000,
            ),
            Customer(
                name="Tokyo Trading Co., Ltd.", customer_type=CustomerType.CONSIGNEE,
                industry="批发零售", country="日本", city="东京",
                address="東京都渋谷区", status="active",
            ),
        ]
        for c in customers:
            db.add(c)
        db.flush()

        # Add contacts for first customer
        contact = CustomerContact(
            customer_id=customers[0].id,
            name="赵经理", title="采购经理",
            phone="+86-21-12345678", mobile="13800138000",
            email="zhao@shanghai-trading.com", wechat="zhao_manager",
            is_primary=1,
        )
        db.add(contact)

        # 4. Create demo order
        order = Order(
            order_no="FF20260501DEMO01",
            shipper_id=customers[0].id,
            consignee_id=customers[2].id,
            transport_mode=TransportMode.SEA,
            trade_term=TradeTerm.FOB,
            port_of_loading="Shanghai",
            port_of_discharge="Tokyo",
            container_type="40HQ",
            container_count=2,
            total_weight=18500.0,
            total_volume=68.0,
            piece_count=200,
            status=OrderStatus.IN_TRANSIT,
            currency="USD",
            sales_person_id=demo_users[0].id,
            operator_id=demo_users[1].id,
        )
        db.add(order)
        db.flush()

        # Order items
        for desc, qty, weight in [("Electronics Components", 100, 50), ("LED Displays", 50, 80), ("Cables & Accessories", 50, 30)]:
            item = OrderItem(
                order_id=order.id, description=desc, quantity=qty,
                unit="pcs", weight_per_unit=weight, package_type="carton",
            )
            db.add(item)

        # 5. Create demo invoice
        invoice = Invoice(
            invoice_no="AR20260501DEMO01",
            invoice_type=InvoiceType.RECEIVABLE,
            status=InvoiceStatus.ISSUED,
            order_id=order.id,
            customer_id=customers[0].id,
            currency="USD",
            tax_rate=0.06,
            subtotal=5200.00,
            tax_amount=312.00,
            total_amount=5512.00,
            paid_amount=0,
            invoice_date=date(2026, 5, 1),
            due_date=date(2026, 5, 31),
            payment_terms="T/T 30 days",
            created_by=admin.id,
        )
        db.add(invoice)
        db.flush()

        for desc, cat, qty, price in [
            ("Ocean Freight", "ocean_freight", 2, 1500),
            ("THC", "thc", 2, 350),
            ("Documentation Fee", "documentation", 1, 200),
            ("Customs Clearance", "customs_clearance", 1, 400),
        ]:
            line = InvoiceLine(
                invoice_id=invoice.id, description=desc, category=cat,
                quantity=qty, unit_price=price, amount=qty * price,
            )
            db.add(line)

        db.commit()
        print("[seed] Database seeded successfully!")
        print("[seed] Admin: admin / admin123")
        print("[seed] Sales: sales01 / password123")
        print("[seed] Operator: operator01 / password123")
        print("[seed] Finance: finance01 / password123")

    except Exception as e:
        db.rollback()
        print(f"[seed] Error: {e}")
        raise
    finally:
        db.close()


if __name__ == "__main__":
    seed()
