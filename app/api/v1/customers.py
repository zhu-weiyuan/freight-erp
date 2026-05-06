"""客户管理路由。"""
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from ...database import get_db
from ...models.customer import Customer, CustomerContact, FollowUpRecord
from ...schemas.customer import (
    CustomerCreate, CustomerUpdate, CustomerResponse,
    ContactCreate, ContactResponse,
    FollowUpCreate, FollowUpResponse,
)
from ...core.security import get_current_user
from ...core.permissions import require_permission
from ...core.tenant import tenant_aware_query, inject_tenant_on_create
from ...models.user import User

router = APIRouter()


@router.get("/", response_model=dict)
def list_customers(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    keyword: Optional[str] = None,
    customer_type: Optional[str] = None,
    status: Optional[str] = None,
    db: Session = Depends(get_db),
    _user: User = Depends(require_permission("customers:read")),
):
    """客户列表（分页 + 搜索）。"""
    q = tenant_aware_query(db, Customer)
    if keyword:
        q = q.filter(Customer.name.ilike(f"%{keyword}%"))
    if customer_type:
        q = q.filter(Customer.customer_type == customer_type)
    if status:
        q = q.filter(Customer.status == status)
    total = q.count()
    customers = q.order_by(Customer.created_at.desc()).offset(skip).limit(limit).all()
    return {
        "total": total,
        "skip": skip,
        "limit": limit,
        "items": [CustomerResponse.model_validate(c) for c in customers],
    }


@router.post("/", response_model=CustomerResponse)
def create_customer(data: CustomerCreate, db: Session = Depends(get_db), _user: User = Depends(require_permission("customers:create"))):
    """创建客户。"""
    customer = Customer(**data.model_dump(exclude={"contacts"}))
    inject_tenant_on_create(customer)
    db.add(customer)
    db.flush()
    for contact_in in data.contacts:
        contact = CustomerContact(customer_id=customer.id, **contact_in.model_dump())
        db.add(contact)
    db.commit()
    db.refresh(customer)
    return customer


@router.get("/{customer_id}", response_model=CustomerResponse)
def get_customer(customer_id: int, db: Session = Depends(get_db), _user: User = Depends(require_permission("customers:read"))):
    """获取客户详情。"""
    customer = tenant_aware_query(db, Customer).filter(Customer.id == customer_id).first()
    if not customer:
        raise HTTPException(status_code=404, detail="客户不存在")
    return customer


@router.put("/{customer_id}", response_model=CustomerResponse)
def update_customer(customer_id: int, data: CustomerUpdate, db: Session = Depends(get_db), _user: User = Depends(require_permission("customers:update"))):
    """更新客户。"""
    customer = tenant_aware_query(db, Customer).filter(Customer.id == customer_id).first()
    if not customer:
        raise HTTPException(status_code=404, detail="客户不存在")
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(customer, field, value)
    db.commit()
    db.refresh(customer)
    return customer


@router.delete("/{customer_id}")
def delete_customer(customer_id: int, db: Session = Depends(get_db), _user: User = Depends(require_permission("customers:delete"))):
    """删除客户（软删除，标记为 inactive）。"""
    customer = tenant_aware_query(db, Customer).filter(Customer.id == customer_id).first()
    if not customer:
        raise HTTPException(status_code=404, detail="客户不存在")
    customer.status = "deleted"
    db.commit()
    return {"message": "已删除"}


# --- Contacts ---

@router.post("/{customer_id}/contacts", response_model=ContactResponse)
def add_contact(customer_id: int, data: ContactCreate, db: Session = Depends(get_db), _user: User = Depends(require_permission("customers:update"))):
    """添加联系人。"""
    customer = tenant_aware_query(db, Customer).filter(Customer.id == customer_id).first()
    if not customer:
        raise HTTPException(status_code=404, detail="客户不存在")
    contact = CustomerContact(customer_id=customer_id, **data.model_dump())
    inject_tenant_on_create(contact)
    db.add(contact)
    db.commit()
    db.refresh(contact)
    return contact


# --- Follow-ups ---

@router.post("/{customer_id}/follow-ups", response_model=FollowUpResponse)
def add_follow_up(
    customer_id: int,
    data: FollowUpCreate,
    current_user: User = Depends(require_permission("customers:update")),
    db: Session = Depends(get_db),
):
    """添加跟进记录。"""
    customer = tenant_aware_query(db, Customer).filter(Customer.id == customer_id).first()
    if not customer:
        raise HTTPException(status_code=404, detail="客户不存在")
    follow_up = FollowUpRecord(
        customer_id=customer_id,
        follow_up_type=data.follow_up_type,
        content=data.content,
        next_follow_up_date=data.next_follow_up_date,
        created_by=current_user.id,
    )
    inject_tenant_on_create(follow_up)
    db.add(follow_up)
    db.commit()
    db.refresh(follow_up)
    return follow_up


@router.get("/{customer_id}/follow-ups", response_model=list[FollowUpResponse])
def list_follow_ups(customer_id: int, skip: int = 0, limit: int = 50, db: Session = Depends(get_db), _user: User = Depends(require_permission("customers:read"))):
    """获取跟进记录列表。"""
    records = (
        tenant_aware_query(db, FollowUpRecord)
        .filter(FollowUpRecord.customer_id == customer_id)
        .order_by(FollowUpRecord.created_at.desc())
        .offset(skip).limit(limit)
        .all()
    )
    return records
