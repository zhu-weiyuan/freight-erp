"""客户管理 API 路由。"""
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from datetime import datetime

from ..database import get_db
from ..models.customer import Customer, CustomerContact, FollowUpRecord, CustomerType, FollowUpType
from pydantic import BaseModel, Field


router = APIRouter()


# ── Pydantic Schemas ──────────────────────────────────────────

class CustomerCreate(BaseModel):
    name: str
    customer_type: CustomerType = CustomerType.BOTH
    industry: Optional[str] = None
    country: Optional[str] = None
    city: Optional[str] = None
    address: Optional[str] = None
    tax_number: Optional[str] = None
    credit_limit: int = 0
    notes: Optional[str] = None


class CustomerUpdate(BaseModel):
    name: Optional[str] = None
    customer_type: Optional[CustomerType] = None
    industry: Optional[str] = None
    country: Optional[str] = None
    city: Optional[str] = None
    address: Optional[str] = None
    tax_number: Optional[str] = None
    credit_limit: Optional[int] = None
    status: Optional[str] = None
    notes: Optional[str] = None


class ContactCreate(BaseModel):
    name: str
    title: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    mobile: Optional[str] = None
    wechat: Optional[str] = None
    is_primary: bool = False


class FollowUpCreate(BaseModel):
    follow_up_type: FollowUpType = FollowUpType.CALL
    content: str
    next_follow_up_date: Optional[datetime] = None


# ── CRUD Operations ───────────────────────────────────────────

@router.get("/", response_model=List[dict])
def list_customers(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    search: Optional[str] = None,
    status: Optional[str] = None,
    db: Session = Depends(get_db),
):
    """客户列表（分页 + 搜索）。"""
    query = db.query(Customer)
    
    if search:
        query = query.filter(
            Customer.name.ilike(f"%{search}%") |
            Customer.industry.ilike(f"%{search}%")
        )
    if status:
        query = query.filter(Customer.status == status)
    
    total = query.count()
    customers = query.order_by(Customer.created_at.desc()).offset((page - 1) * page_size).limit(page_size).all()
    
    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "items": [
            {
                "id": c.id,
                "name": c.name,
                "customer_type": c.customer_type.value,
                "industry": c.industry,
                "country": c.country,
                "city": c.city,
                "credit_limit": c.credit_limit,
                "balance": c.balance,
                "status": c.status,
                "created_at": c.created_at.isoformat() if c.created_at else None,
            }
            for c in customers
        ],
    }


@router.get("/{customer_id}")
def get_customer(customer_id: int, db: Session = Depends(get_db)):
    """获取客户详情（含联系人和跟进记录）。"""
    customer = db.query(Customer).filter(Customer.id == customer_id).first()
    if not customer:
        raise HTTPException(404, "客户不存在")
    
    return {
        "id": customer.id,
        "name": customer.name,
        "customer_type": customer.customer_type.value,
        "industry": customer.industry,
        "country": customer.country,
        "city": customer.city,
        "address": customer.address,
        "tax_number": customer.tax_number,
        "credit_limit": customer.credit_limit,
        "balance": customer.balance,
        "status": customer.status,
        "notes": customer.notes,
        "contacts": [
            {"id": c.id, "name": c.name, "title": c.title, "email": c.email, "phone": c.phone, "mobile": c.mobile, "wechat": c.wechat, "is_primary": c.is_primary}
            for c in customer.contacts
        ],
        "follow_ups": [
            {"id": f.id, "type": f.follow_up_type.value, "content": f.content, "next_follow_up_date": f.next_follow_up_date.isoformat() if f.next_follow_up_date else None, "created_at": f.created_at.isoformat()}
            for f in customer.follow_ups.order_by(FollowUpRecord.created_at.desc()).limit(20)
        ],
    }


@router.post("/", status_code=201)
def create_customer(data: CustomerCreate, db: Session = Depends(get_db)):
    """创建客户。"""
    customer = Customer(**data.model_dump())
    db.add(customer)
    db.commit()
    db.refresh(customer)
    return {"id": customer.id, "name": customer.name, "message": "客户创建成功"}


@router.put("/{customer_id}")
def update_customer(customer_id: int, data: CustomerUpdate, db: Session = Depends(get_db)):
    """更新客户。"""
    customer = db.query(Customer).filter(Customer.id == customer_id).first()
    if not customer:
        raise HTTPException(404, "客户不存在")
    
    for key, value in data.model_dump(exclude_unset=True).items():
        setattr(customer, key, value)
    
    db.commit()
    db.refresh(customer)
    return {"id": customer.id, "name": customer.name, "message": "客户更新成功"}


@router.post("/{customer_id}/contacts", status_code=201)
def add_contact(customer_id: int, data: ContactCreate, db: Session = Depends(get_db)):
    """添加联系人。"""
    customer = db.query(Customer).filter(Customer.id == customer_id).first()
    if not customer:
        raise HTTPException(404, "客户不存在")
    
    contact = CustomerContact(customer_id=customer_id, **data.model_dump())
    db.add(contact)
    db.commit()
    return {"id": contact.id, "name": contact.name, "message": "联系人添加成功"}


@router.post("/{customer_id}/follow-ups", status_code=201)
def add_follow_up(customer_id: int, data: FollowUpCreate, db: Session = Depends(get_db)):
    """添加跟进记录。"""
    customer = db.query(Customer).filter(Customer.id == customer_id).first()
    if not customer:
        raise HTTPException(404, "客户不存在")
    
    follow_up = FollowUpRecord(customer_id=customer_id, **data.model_dump())
    db.add(follow_up)
    db.commit()
    return {"id": follow_up.id, "message": "跟进记录添加成功"}
