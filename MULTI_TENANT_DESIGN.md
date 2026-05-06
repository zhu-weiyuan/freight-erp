# 模块 B：多租户支持 — 详细设计文档

> **编制**: 小策 (PM)
> **日期**: 2026-05-06
> **状态**: 设计评审中

---

## 1. 隔离方案选型

### 方案对比

| 维度 | Row-Level Security (RLS) | Schema 隔离 | 独立数据库 |
|------|--------------------------|-------------|-----------|
| **实现复杂度** | 🟢 低 — 只需加 `tenant_id` 列 + 查询过滤 | 🟠 中 — 每个租户一套 schema，Alembic 需 per-tenant 迁移 | 🔴 高 — 每个租户一个数据库实例 |
| **数据隔离强度** | 🟡 逻辑隔离（代码层保证） | 🟡 逻辑隔离（DB schema 级别） | 🟢 物理隔离 |
| **对现有代码改动** | 🟢 小 — Model 加字段，Query 加过滤 | 🟠 中 — 所有查询需指定 schema | 🔴 大 — 需要连接池管理 |
| **跨租户查询** | 🟢 容易（super_admin 统计） | 🟠 麻烦（需跨 schema JOIN） | 🔴 极难 |
| **运维成本** | 🟢 低 | 🟠 中（schema 数量膨胀） | 🔴 高 |
| **PostgreSQL RLS** | 可选增强（DB 层兜底） | 原生支持 | 原生支持 |
| **SQLite 兼容** | ✅ 支持 | ❌ 不支持 | ❌ 不支持 |

### ✅ 推荐方案：Row-Level Security（应用层 + 可选 DB 层兜底）

**理由**：
1. FreightFlow 当前用 SQLite 开发，schema 隔离不兼容
2. 现有代码改动最小 — 加字段 + 加过滤，不改查询结构
3. 支持 super_admin 跨租户统计（报表模块需要）
4. 后期可加 PostgreSQL RLS 作为 DB 层兜底

---

## 2. 数据模型设计

### 2.1 Tenant 表

```python
# app/models/tenant.py

class TenantStatus(str, enum.Enum):
    ACTIVE = "active"
    SUSPENDED = "suspended"
    CANCELLED = "cancelled"

class TenantPlan(str, enum.Enum):
    FREE = "free"           # 免费版：5 用户，100 订单/月
    BASIC = "basic"         # 基础版：20 用户，1000 订单/月
    PRO = "pro"             # 专业版：100 用户，不限订单
    ENTERPRISE = "enterprise"  # 企业版：不限

class Tenant(Base):
    __tablename__ = "tenants"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False)                    # 公司名称
    slug = Column(String(50), unique=True, nullable=False)        # URL 友好标识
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

### 2.2 现有表加 tenant_id

需要加 `tenant_id` 外键的表：

| 表名 | 字段 | 说明 |
|------|------|------|
| `users` | `tenant_id` | 用户所属租户 |
| `customers` | `tenant_id` | 客户归属 |
| `orders` | `tenant_id` | 订单归属 |
| `shipments` | `tenant_id` | 货运归属 |
| `invoices` | `tenant_id` | 发票归属 |
| `documents` | `tenant_id` | 单证归属 |
| `audit_logs` | `tenant_id` | 审计日志归属 |
| `charge_templates` | `tenant_id` | 费用模板归属 |
| `credit_limits` | `tenant_id` | 信用额度归属 |
| `reports` | `tenant_id` | 报表快照归属 |

**不需要加的表**：
- `tenants` — 自身
- `exchange_rates` — 全局共享数据

### 2.3 User 表扩展

```python
# User 模型新增字段
tenant_id = Column(Integer, ForeignKey("tenants.id"), nullable=False, index=True)
is_tenant_admin = Column(Boolean, default=False)  # 租户管理员

# 关系
tenant = relationship("Tenant", back_populates="users")
```

---

## 3. 核心实现：数据隔离层

### 3.1 Tenant Context（请求级上下文）

```python
# app/core/tenant.py

from contextvars import ContextVar

# 当前请求的 tenant_id（线程安全）
_current_tenant_id: ContextVar[Optional[int]] = ContextVar("current_tenant_id", default=None)

def set_current_tenant(tenant_id: int) -> None:
    _current_tenant_id.set(tenant_id)

def get_current_tenant_id() -> Optional[int]:
    return _current_tenant_id.get()

def require_tenant_id() -> int:
    tid = get_current_tenant_id()
    if tid is None:
        raise HTTPException(status_code=400, detail="缺少租户上下文")
    return tid
```

### 3.2 FastAPI 中间件注入

```python
# app/core/middleware.py — 新增 TenantMiddleware

class TenantMiddleware(BaseHTTPMiddleware):
    """
    从 JWT 中提取 tenant_id 并注入到请求上下文。
    放在认证中间件之后。
    """
    async def dispatch(self, request, call_next):
        # 跳过公开路由
        if request.url.path in ("/api/v1/auth/login", "/api/v1/auth/register", "/health"):
            return await call_next(request)

        # 从已认证的 user 对象获取 tenant_id
        # 注意：需要在认证完成后执行，或从 token 直接解析
        auth_header = request.headers.get("authorization")
        if auth_header and auth_header.startswith("Bearer "):
            token = auth_header.split(" ", 1)[1]
            payload = decode_access_token(token)
            if payload:
                tenant_id = payload.get("tenant_id")
                if tenant_id:
                    set_current_tenant(tenant_id)

        response = await call_next(request)
        return response
```

### 3.3 自动注入 Query 过滤（核心！）

方案：**SQLAlchemy Event Listener + 自动追加 tenant_id 过滤**

```python
# app/core/tenant_query.py

from sqlalchemy import event
from sqlalchemy.orm import Session

# 需要租户隔离的 Model 列表
_TENANT_MODELS = set()

def tenant_aware(model_class):
    """装饰器：标记 Model 需要租户隔离"""
    _TENANT_MODELS.add(model_class)
    return model_class

# 方案 A：在 Session.query 时自动追加过滤（推荐）
# 方案 B：使用 SQLAlchemy event before_compile（更侵入但更安全）

# 推荐方案 A：封装一个 tenant_aware_query 函数
def tenant_query(db: Session, model):
    """返回自动带 tenant_id 过滤的 Query"""
    query = db.query(model)
    if model in _TENANT_MODELS:
        tenant_id = get_current_tenant_id()
        if tenant_id is not None:
            # super_admin 可以不带 tenant_id（跨租户查询）
            query = query.filter(model.tenant_id == tenant_id)
    return query
```

### 3.4 Service 层适配策略

**两种方案**：

**方案 A：全局自动过滤（推荐）**
- 用 `tenant_query(db, Model)` 替代 `db.query(Model)`
- Service 层改动最小，只需替换查询入口
- 风险：如果有人直接用 `db.query()` 绕过，会泄露数据

**方案 B：显式传递 tenant_id**
- 每个 Service 构造函数接收 `tenant_id`
- 更安全，但改动量大
- 适合后续重构时逐步迁移

**✅ 推荐方案 A**，配合代码审查确保所有查询走 `tenant_query()`

---

## 4. JWT 改造

### 4.1 Token Payload 扩展

```python
# 登录时
token_data = {
    "sub": str(user.id),
    "tenant_id": user.tenant_id,       # 新增
    "role": user.role,
    "is_tenant_admin": user.is_tenant_admin,  # 新增
}
```

### 4.2 注册流程

```python
# 注册时需要选择/创建租户
# 方案 1：注册时创建新租户（SaaS 模式）
# 方案 2：邀请制（管理员邀请用户加入已有租户）
# 推荐：先支持方案 1，后续加方案 2

@router.post("/register")
def register(data: UserRegister, db=Depends(get_db)):
    # 1. 创建 Tenant
    tenant = Tenant(name=data.company_name, slug=generate_slug(data.company_name))
    db.add(tenant)
    db.flush()

    # 2. 创建 User（自动关联 tenant）
    user = User(
        username=data.username,
        ...,
        tenant_id=tenant.id,
        is_tenant_admin=True,  # 注册者自动成为租户管理员
    )
```

---

## 5. 权限矩阵更新

| 角色 | 租户内权限 | 跨租户权限 |
|------|-----------|-----------|
| `super_admin` | 所有 | ✅ 可查看所有租户数据 |
| `admin`（租户管理员） | 租户内所有 | ❌ |
| `operator` | 业务操作 | ❌ |
| `viewer` | 只读 | ❌ |

**新增权限**：
- `tenants:read` — 查看租户信息（super_admin）
- `tenants:create` — 创建租户（super_admin）
- `tenants:update` — 修改租户（super_admin + 租户管理员）
- `tenants:manage` — 管理租户成员（租户管理员）

---

## 6. Alembic 迁移策略

### 6.1 迁移步骤

```
Step 1: 创建 tenants 表
Step 2: 插入默认租户（"默认租户" / "default"）
Step 3: 所有现有表添加 tenant_id 列（NOT NULL, default=1）
Step 4: 创建索引
Step 5: 验证数据完整性
```

### 6.2 存量数据处理

```python
# 迁移脚本中
def upgrade():
    # 1. 创建 tenants 表
    op.create_table("tenants", ...)

    # 2. 插入默认租户
    op.execute("""
        INSERT INTO tenants (id, name, slug, status, plan, max_users, max_orders_per_month)
        VALUES (1, '默认租户', 'default', 'active', 'enterprise', 9999, 9999)
    """)

    # 3. 所有业务表加 tenant_id
    for table in ["users", "customers", "orders", "shipments", "invoices",
                   "documents", "audit_logs", "charge_templates", "credit_limits", "reports"]:
        op.add_column(table, sa.Column("tenant_id", sa.Integer, sa.ForeignKey("tenants.id"), nullable=False, server_default="1"))
        op.create_index(f"ix_{table}_tenant_id", table, ["tenant_id"])
```

---

## 7. 测试策略

### 7.1 核心测试用例

| 测试 | 描述 | 优先级 |
|------|------|--------|
| `test_tenant_data_isolation` | A 租户看不到 B 租户的订单/客户/发票 | 🔴 P0 |
| `test_tenant_user_assignment` | 用户只能属于一个租户 | 🔴 P0 |
| `test_super_admin_cross_tenant` | super_admin 可以查看所有租户数据 | 🟠 P1 |
| `test_tenant_registration` | 注册时自动创建租户 | 🟠 P1 |
| `test_tenant_quota_enforcement` | 超过配额时拒绝创建 | 🟡 P2 |
| `test_tenant_deactivation` | 停用租户后所有用户无法登录 | 🟡 P2 |
| `test_existing_data_migration` | 迁移后存量数据归属默认租户 | 🔴 P0 |

### 7.2 Fixture 更新

```python
# conftest.py — 需要更新
@pytest.fixture
def tenant(db_session):
    """创建测试租户"""
    t = Tenant(name="Test Co", slug="test-co", plan=TenantPlan.PRO)
    db_session.add(t)
    db_session.flush()
    return t

@pytest.fixture
def admin_user(db_session, tenant):
    """创建管理员用户（关联租户）"""
    user = User(..., tenant_id=tenant.id, is_tenant_admin=True)
    ...
```

---

## 8. 实施顺序

```
B-1 (3h)  Tenant 模型 + 各表加 tenant_id
  ↓
B-2 (3h)  Alembic 迁移脚本 + 存量数据处理
  ↓
B-3 (6h)  tenant_query() + 中间件 + Service 层适配  ← 核心
  ↓
B-4 (4h)  API 层 tenant context + 权限检查
  ↓
B-5 (4h)  所有 Service 适配 tenant_query()
  ↓
B-6 (3h)  租户管理 CRUD API
  ↓
B-7 (3h)  租户管理前端页面
  ↓
B-8 (2h)  JWT + 注册流程改造
  ↓
B-9 (4h)  多租户隔离测试
```

---

## 9. 风险与缓解

| 风险 | 缓解措施 |
|------|---------|
| 遗漏某个查询未加 tenant 过滤 | 代码审查 + 写一个测试用例验证"无 tenant_id 查询返回空" |
| 存量数据迁移失败 | 迁移脚本先在开发环境验证，备份后再跑 |
| 性能下降（每个查询多一个 WHERE） | `tenant_id` 加索引，影响可忽略 |
| super_admin 跨租户报表逻辑复杂 | 报表模块已有独立实现，只需移除 tenant 过滤 |
