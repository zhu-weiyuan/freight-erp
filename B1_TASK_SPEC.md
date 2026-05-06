# B-1: Tenant 模型 + 各表加 tenant_id

> **编制**: 小策 (PM)
> **日期**: 2026-05-06
> **状态**: 待启动
> **前置条件**: A-2~A-8 已完成 ✅
> **预估工时**: 3h
> **执行人**: 小朱

---

## 目标

1. 创建 `Tenant` 模型
2. `User` 模型加 `tenant_id` + `is_tenant_admin`
3. 所有业务表加 `tenant_id` 外键
4. 更新 `__init__.py` 导出
5. 不写 Alembic 迁移（B-2 做）

---

## 详细规格

### 1. 创建 `app/models/tenant.py`

```python
"""租户模型。"""
from datetime import datetime
import enum
from sqlalchemy import Column, Integer, String, DateTime, Enum as SAEnum
from sqlalchemy.orm import relationship
from ..database import Base


class TenantStatus(str, enum.Enum):
    ACTIVE = "active"
    SUSPENDED = "suspended"
    CANCELLED = "cancelled"


class TenantPlan(str, enum.Enum):
    FREE = "free"               # 5 用户，100 订单/月
    BASIC = "basic"             # 20 用户，1000 订单/月
    PRO = "pro"                 # 100 用户，不限订单
    ENTERPRISE = "enterprise"   # 不限


class Tenant(Base):
    __tablename__ = "tenants"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False)                 # 公司名称
    slug = Column(String(50), unique=True, nullable=False)     # URL 标识
    status = Column(SAEnum(TenantStatus), default=TenantStatus.ACTIVE)
    plan = Column(SAEnum(TenantPlan), default=TenantPlan.FREE)

    # 配额
    max_users = Column(Integer, default=5)
    max_orders_per_month = Column(Integer, default=100)

    # 联系信息
    contact_name = Column(String(100))
    contact_email = Column(String(200))
    contact_phone = Column(String(50))

    # 时间戳
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # 关系
    users = relationship("User", back_populates="tenant")
```

### 2. 修改 `app/models/user.py`

在 `User` 类中添加两个字段：

```python
# 在 role 字段之后添加
tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=False, index=True)
is_tenant_admin = Column(Boolean, default=False)

# 添加关系
tenant = relationship("Tenant", back_populates="users")
```

需要在文件顶部导入：
```python
from sqlalchemy import ForeignKey
```

### 3. 业务表加 tenant_id

以下表都需要加 `tenant_id` 外键字段：

| 文件 | 模型 | 添加内容 |
|------|------|---------|
| `customer.py` | Customer | `tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=False, index=True)` |
| `order.py` | Order | 同上 |
| `shipment.py` | Shipment | 同上 |
| `invoice.py` | Invoice | 同上 |
| `document.py` | Document | 同上 |
| `audit.py` | AuditLog | 同上 |
| `charge_template.py` | ChargeTemplate | 同上 |
| `credit_limit.py` | CreditLimit | 同上 |
| `report.py` | Report | 同上 |

**不需要加的表**：
- `tenants` — 自身
- `exchange_rate.py` — 全局共享
- `customer.py` 中的 `CustomerContact` / `FollowUpRecord` — 通过 Customer 关联
- `order.py` 中的 `OrderItem` — 通过 Order 关联
- `invoice.py` 中的 `InvoiceLine` / `PaymentRecord` — 通过 Invoice 关联

每个修改的文件顶部需要导入：
```python
from sqlalchemy import ForeignKey
```

### 4. 更新 `app/models/__init__.py`

添加导入：
```python
from .tenant import Tenant, TenantStatus, TenantPlan
```

添加到 `__all__`：
```python
"Tenant", "TenantStatus", "TenantPlan",
```

### 5. 更新 `app/database.py` 的 `init_db()`

在 import 列表中加入 `tenant`：
```python
from .models import tenant, user, customer, order, shipment, invoice  # noqa: F401
```

---

## 验收标准

1. `python -c "from app.models import Tenant; print('OK')"` 不报错
2. 所有现有测试仍然通过（`python -m pytest tests/ -x`）
3. `tenant_id` 字段在每个业务表中存在且有 `ForeignKey` 约束
4. `User.tenant` 关系可用
5. 不创建 Alembic 迁移文件（B-2 负责）

---

## 注意事项

- **不要改现有测试** — tenant_id 暂时 nullable=True 或用 default 值，避免破坏 fixtures
- 实际上设计要求 `nullable=False`，但因为还没有迁移，SQLite 不会自动加列
- 如果测试报错，可以临时把 `nullable=False` 改为 `nullable=True`，等 B-2 迁移时再改回来
- **保持现有功能不变** — 这是纯模型层改动，不涉及 API/Service 层
