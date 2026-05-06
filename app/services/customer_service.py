"""客户管理业务逻辑。"""
from sqlalchemy.orm import Session
from ..models.customer import Customer, CustomerContact, FollowUpRecord
from ..core.tenant import tenant_aware_query, inject_tenant_on_create


class CustomerService:
    def __init__(self, db: Session):
        self.db = db

    def get_customer(self, customer_id: int) -> Customer | None:
        return tenant_aware_query(self.db, Customer).filter(Customer.id == customer_id).first()

    def search_customers(
        self, keyword: str = "", page: int = 1, page_size: int = 50
    ) -> tuple[list[Customer], int]:
        q = tenant_aware_query(self.db, Customer).filter(Customer.status != "deleted")
        if keyword:
            q = q.filter(Customer.name.ilike(f"%{keyword}%"))
        total = q.count()
        items = q.order_by(Customer.created_at.desc()).offset((page - 1) * page_size).limit(page_size).all()
        return items, total

    def create_customer(self, data: dict, contacts: list[dict] = None) -> Customer:
        customer = Customer(**{k: v for k, v in data.items() if k != "contacts"})
        inject_tenant_on_create(customer)
        self.db.add(customer)
        self.db.flush()
        for c_data in (contacts or []):
            contact = CustomerContact(customer_id=customer.id, **c_data)
            inject_tenant_on_create(contact)
            self.db.add(contact)
        self.db.commit()
        self.db.refresh(customer)
        return customer

    def update_customer(self, customer_id: int, data: dict) -> Customer | None:
        customer = self.get_customer(customer_id)
        if not customer:
            return None
        for k, v in data.items():
            setattr(customer, k, v)
        self.db.commit()
        self.db.refresh(customer)
        return customer

    def soft_delete(self, customer_id: int) -> bool:
        customer = self.get_customer(customer_id)
        if not customer:
            return False
        customer.status = "deleted"
        self.db.commit()
        return True
