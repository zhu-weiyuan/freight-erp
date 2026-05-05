# Phase 3A — 生产就绪准备任务拆解

> **审查人**: 小策 (PM)  
> **审查日期**: 2026-05-06  
> **目标**: 修复 6 个 P0 阻塞问题，使项目达到生产就绪状态

---

## 代码审查发现摘要

| 问题编号 | 严重等级 | 现状描述 |
|----------|---------|---------|
| P0-1 | 🔴 阻塞 | `database.py` 导入了 `asyncpg/AsyncSession` 但未使用，全部路由用 sync Session；`.env.example` 配置 `postgresql+asyncpg://` URL，部署 PostgreSQL 会直接崩溃 |
| P0-2 | 🟠 架构 | `orders.py::create_order()` 完整复制了 `OrderService.create_order()` 的逻辑（约 15 行），绕过了 Service 层；但 `update_order_status()` 正确使用了 Service |
| P0-3 | 🔴 安全 | 至少 **24 个 API 端点** 缺少鉴权，任何人可访问订单/客户/发票/仪表盘数据 |
| P0-4 | 🔴 运行时错误 | `_get_current_user` 在 `auth.py` 和 `permissions.py` 各定义一次；`require_permission()` 引用了错误的签名（期望 `token: str` 参数但 FastAPI 无法注入），**documents 路由的权限检查全部静默失败** |
| P0-5 | 🟠 安全 | `config.py` 硬编码 `SECRET_KEY = "dev-secret-key-change-me-in-production-xyz123"`，生产环境 JWT 可被任何人伪造 |
| P0-6 | 🟡 运维 | Alembic 已配置但 `alembic/versions/` 为空，无基线迁移；应用依赖 `Base.metadata.create_all()` 建表，无法管理数据库版本 |

---

## 优先级排序总览

| 优先级 | 任务编号 | 任务名称 | 预估工时 | 依赖 |
|--------|----------|----------|----------|------|
| P1 | TASK-1 | 统一认证依赖：合并 `_get_current_user` + 修复 `require_permission()` | 3h | 无 |
| P2 | TASK-2 | API 鉴权全覆盖 | 4h | TASK-1 |
| P3 | TASK-3 | 移除硬编码 SECRET_KEY，改为环境变量强制校验 | 1.5h | 无 |
| P3 | TASK-4 | 修复同步/异步架构冲突 | 2h | 无 |
| P4 | TASK-5 | 重构 orders.py 使用 OrderService | 2h | 无（但建议 TASK-6 之后） |
| P5 | TASK-6 | 建立 Alembic 迁移基线 | 3h | 无 |

**总预估工时**: ~15.5 小时（约 2 个工作日）

### 依赖关系图

```
TASK-1 ─────┐
            ├──→ TASK-2 (鉴权全覆盖)
TASK-3      │    (必须等 TASK-1 完成，因为需要正确的认证依赖)
TASK-4      │
TASK-5 ─────┘
TASK-6      (独立，可随时执行)
```

---

## 详细任务清单

---

### TASK-1: 统一认证依赖 — 合并 `_get_current_user` + 修复 `require_permission()`

- **问题编号**: P0-4
- **优先级**: P1（最高 — 阻塞所有其他安全修复）
- **预估工时**: 3h

#### 涉及文件

| 文件 | 操作类型 |
|------|---------|
| `app/core/security.py` | 修改 — 新增统一认证依赖函数 |
| `app/api/v1/auth.py` | 修改 — 删除 `_get_current_user`，改为从 security 导入 |
| `app/core/permissions.py` | 修改 — 重写 `require_permission()` + 删除错误的 `get_current_active_user()` |
| `app/api/v1/orders.py` | 修改 — 更新 import |
| `app/api/v1/customers.py` | 修改 — 更新 import |
| `app/api/v1/invoices.py` | 修改 — 更新 import |
| `app/api/v1/documents.py` | 修改 — 更新 require_permission 调用 |

#### 当前问题分析

**`auth.py` 中的 `_get_current_user`**（正确的实现）：
```python
async def _get_current_user(
    authorization: Optional[str] = Header(None),   # ← FastAPI 自动注入 Header
    db: Session = Depends(get_db),
) -> User:
```

**`permissions.py` 中的 `get_current_active_user`**（错误的实现）：
```python
async def get_current_active_user(
    token: str,                    # ← ❌ FastAPI 不知道从哪里注入 token！
    db: Session = Depends(get_db),
):
```

`require_permission()` 引用了这个错误函数，导致 documents 路由的权限检查 **全部静默失败**（FastAPI 无法解析 `token: str` 参数）。

#### 修改内容

1. **在 `app/core/security.py` 中新增统一的 `get_current_user` 依赖**：
   ```python
   from fastapi import Depends, Header, HTTPException
   from typing import Optional
   
   async def get_current_user(
       authorization: Optional[str] = Header(None),
       db: Session = Depends(get_db),
   ) -> User:
       """统一认证依赖 — 从 Authorization header 解析 JWT 并返回当前用户。"""
       if not authorization or not authorization.startswith("Bearer "):
           raise HTTPException(status_code=401, detail="缺少认证令牌")
       token = authorization.split(" ", 1)[1]
       payload = decode_access_token(token)
       if payload is None:
           raise HTTPException(status_code=401, detail="无效的认证令牌")
       user_id = payload.get("sub")
       if not user_id:
           raise HTTPException(status_code=401, detail="令牌信息不完整")
       from ..models.user import User
       user = db.query(User).filter(User.id == int(user_id)).first()
       if user is None or not user.is_active:
           raise HTTPException(status_code=401, detail="用户不存在或已禁用")
       return user
   ```

2. **在 `app/core/permissions.py` 中重写 `require_permission()`**：
   ```python
   def require_permission(permission: str):
       """FastAPI dependency that requires a specific permission."""
       def _check(current_user: User = Depends(get_current_user)):
           if not has_permission(current_user, permission):
               raise HTTPException(
                   status_code=status.HTTP_403_FORBIDDEN,
                   detail=f"缺少权限: {permission}",
               )
           return current_user
       return _check
   ```
   删除 `get_current_active_user()` 函数。

3. **在 `app/api/v1/auth.py` 中**：删除 `_get_current_user`，改为：
   ```python
   from ...core.security import get_current_user as _get_current_user
   ```

4. **在所有路由文件中**：将 `from .auth import _get_current_user` 改为从 `core.security` 导入。

#### 验证方式

- [ ] `pytest tests/test_security.py` — 认证相关测试通过
- [ ] 手动测试 documents 路由的权限检查是否生效（用无权限用户调用应返回 403）
- [ ] 确认所有使用 `_get_current_user` 的路由仍正常工作

---

### TASK-2: API 鉴权全覆盖

- **问题编号**: P0-3
- **优先级**: P2（依赖 TASK-1）
- **预估工时**: 4h

#### 涉及文件

| 文件 | 需要添加鉴权的端点 |
|------|-------------------|
| `app/api/v1/orders.py` | `GET /`, `GET /{id}`, `PUT /{id}` |
| `app/api/v1/customers.py` | `GET /`, `POST /`, `GET /{id}`, `PUT /{id}`, `DELETE /{id}`, `POST /{id}/contacts`, `GET /{id}/follow-ups` |
| `app/api/v1/invoices.py` | `GET /`, `GET /{id}`, `PUT /{id}`, `POST /{id}/payment`, `POST /{id}/issue` |
| `app/api/v1/dashboard.py` | `GET /` |
| `app/api/v1/shipments.py` | 全部端点（当前无任何鉴权） |
| `app/api/v1/documents.py` | `GET /`, `GET /{id}`, `POST /generate`, `GET /download/{id}` |

#### 修改内容

**策略**：每个路由模块使用统一的 `get_current_user` 依赖 + `require_permission()` 做细粒度控制。

**推荐权限映射**：

| 端点 | 权限要求 |
|------|---------|
| `GET /orders/` | `orders:read` |
| `PUT /orders/{id}` | `orders:update` |
| `GET /customers/` | `customers:read` |
| `POST /customers/` | `customers:create` |
| `PUT /customers/{id}` | `customers:update` |
| `DELETE /customers/{id}` | `customers:delete` |
| `GET /invoices/` | `invoices:read` |
| `PUT /invoices/{id}` | `invoices:update` |
| `POST /invoices/{id}/payment` | `invoices:update` |
| `POST /invoices/{id}/issue` | `invoices:create` |
| `GET /dashboard/` | 任意认证用户（只需 `get_current_user`） |
| Shipments 全部 | `shipments:read` / `shipments:*` |
| Documents read | `documents:read` |

**示例修改（orders.py）**：
```python
from ...core.security import get_current_user
from ...core.permissions import require_permission

@router.get("/", response_model=dict)
def list_orders(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    status: Optional[str] = None,
    transport_mode: Optional[str] = None,
    keyword: Optional[str] = None,
    db: Session = Depends(get_db),
    _user: User = Depends(require_permission("orders:read")),  # ← 新增
):
```

**dashboard 特殊处理**：只需认证，不需要特定权限。
```python
@router.get("/")
def get_dashboard(
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),  # ← 仅要求登录
):
```

#### 验证方式

- [ ] 未携带 token 访问任意受保护端点 → 返回 401
- [ ] 携带过期/无效 token → 返回 401
- [ ] 低权限用户访问高权限端点 → 返回 403
- [ ] `GET /dashboard/` 只需登录即可访问
- [ ] 运行完整测试套件确认无回归

---

### TASK-3: 移除硬编码 SECRET_KEY，改为环境变量强制校验

- **问题编号**: P0-5
- **优先级**: P3（独立任务）
- **预估工时**: 1.5h

#### 涉及文件

| 文件 | 操作类型 |
|------|---------|
| `app/config.py` | 修改 — SECRET_KEY 改为环境变量读取 + 校验 |
| `.env.example` | 确认已有 SECRET_KEY 配置（已存在） |
| `.gitignore` | 确认 `.env` 已被忽略 |

#### 当前问题

```python
# config.py — 硬编码开发密钥
SECRET_KEY: str = "dev-secret-key-change-me-in-production-xyz123"
```

任何人拿到这个 key 都可以伪造 JWT token，获得任意用户身份。

#### 修改内容

1. **`app/config.py`**：
   ```python
   class Settings(BaseSettings):
       # ...
       
       # JWT — 生产环境必须从环境变量读取
       SECRET_KEY: str
   
       @model_validator(mode="after")
       def validate_secret_key(self) -> "Settings":
           if self.SECRET_KEY == "dev-secret-key-change-me-in-production-xyz123":
               import warnings
               warnings.warn(
                   "⚠️  正在使用开发 SECRET_KEY！生产环境必须设置 SECRET_KEY 环境变量。"
                   "\n生成密钥: python -c \"import secrets; print(secrets.token_urlsafe(32))\"",
                   RuntimeWarning,
               )
           if len(self.SECRET_KEY) < 32:
               raise ValueError("SECRET_KEY 长度至少 32 字符")
           return self
   ```

2. **`.env.example`**：已有 `SECRET_KEY=your-super-secret-key-change-this-in-production`，确认格式正确。

3. **`.gitignore`**：确认包含 `.env`（已确认）。

#### 验证方式

- [ ] 不设置 SECRET_KEY 启动 → 应用拒绝启动或显示明确警告
- [ ] 设置短密钥 (< 32 字符) → 启动失败
- [ ] 从 `.env` 文件读取长密钥 → 正常启动
- [ ] 用旧硬编码 key 生成的 token 在新环境下失效

---

### TASK-4: 修复同步/异步架构冲突

- **问题编号**: P0-1
- **优先级**: P3（独立任务）
- **预估工时**: 2h

#### 涉及文件

| 文件 | 操作类型 |
|------|---------|
| `app/database.py` | 修改 — 移除未使用的 async 导入 |
| `.env.example` | 修改 — DATABASE_URL 改为同步驱动前缀 |
| `requirements.txt` | 可选 — 评估是否保留 asyncpg |

#### 当前问题

```python
# database.py — 导入了从未使用的异步模块
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker

# .env.example — URL 使用异步驱动前缀
DATABASE_URL=postgresql+asyncpg://freightflow:freightflow_dev@localhost:5432/freightflow
```

全部路由和服务使用 sync `Session`。如果按 `.env.example` 配置部署 PostgreSQL，`create_engine("postgresql+asyncpg://...")` 会报错，因为 sync engine 不支持 asyncpg 驱动。

#### 修改内容

**方案选择：保持同步架构**（当前代码 100% sync，迁移到全异步需重写所有路由/服务，工作量过大）

1. **`app/database.py`**：移除未使用的 async 导入
   ```python
   from sqlalchemy import create_engine
   from sqlalchemy.orm import sessionmaker, declarative_base, Session
   
   # 删除: from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
   ```

2. **`.env.example`**：改为同步驱动
   ```diff
   - DATABASE_URL=postgresql+asyncpg://freightflow:freightflow_dev@localhost:5432/freightflow
   + DATABASE_URL=postgresql://freightflow:freightflow_dev@localhost:5432/freightflow
   ```

3. **`requirements.txt`**：
   - 移除 `asyncpg>=0.29.0`（当前未使用）
   - 添加 `psycopg2-binary>=2.9.0`（PostgreSQL 同步驱动，生产可换 psycopg2）

#### 验证方式

- [ ] SQLite 模式正常启动和运行
- [ ] 配置 PostgreSQL URL (`postgresql://...`) 能正常连接
- [ ] 所有现有测试通过
- [ ] `requirements.txt` 安装无冲突

---

### TASK-5: 重构 orders.py — create_order 使用 OrderService

- **问题编号**: P0-2
- **优先级**: P4（架构改进，不阻塞部署）
- **预估工时**: 2h

#### 涉及文件

| 文件 | 操作类型 |
|------|---------|
| `app/api/v1/orders.py` | 修改 — create_order 改用 OrderService |
| `app/services/order_service.py` | 可选 — 微调以支持通知回调 |

#### 当前问题

```python
# orders.py::create_order — 重复了 OrderService.create_order 的 15 行逻辑
def create_order(...):
    order_no = _generate_order_no()          # ← OrderService 已有 generate_order_no()
    order_data = data.model_dump(...)        # ← OrderService 已有相同处理
    order = Order(**order_data)              # ← OrderService 已有
    db.add(order); db.flush()               # ← OrderService 已有
    for item_in in data.items: ...          # ← OrderService 已有
    db.commit(); db.refresh(order)          # ← OrderService 已有
```

但 `update_order_status()` 正确使用了 `OrderService`。

#### 修改内容

1. **`orders.py::create_order`** 改为：
   ```python
   @router.post("/", response_model=OrderResponse)
   async def create_order(
       data: OrderCreate,
       current_user: User = Depends(_get_current_user),
       db: Session = Depends(get_db),
   ):
       service = OrderService(db)
       order = service.create_order(
           data=data.model_dump(exclude={"items"}),
           items=[item.model_dump() for item in data.items],
           sales_person_id=current_user.id,
       )
       # Notify (non-blocking)
       try:
           await notify_order_status_changed(order.order_no, "none", order.status, current_user.id)
       except Exception:
           pass
       return order
   ```

2. **删除 `orders.py` 中的 `_generate_order_no()`**（已在 OrderService 中）。

3. **检查其他路由是否有类似问题**：
   - `invoices.py::create_invoice` — 有发票号生成逻辑，但 InvoiceService 未实现 create，需评估是否也要重构
   - `shipments.py::create_shipment` — 有 `_generate_shipment_no()`，同样需评估

#### 验证方式

- [ ] 创建订单功能正常（包括 order_no 格式、items 关联）
- [ ] 通知仍然触发
- [ ] 运行 `tests/test_services.py` 确认 OrderService 测试通过
- [ ] 运行 `tests/test_api.py` 确认 API 测试通过

---

### TASK-6: 建立 Alembic 迁移基线

- **问题编号**: P0-6
- **优先级**: P5（独立任务，运维必需）
- **预估工时**: 3h

#### 涉及文件

| 文件 | 操作类型 |
|------|---------|
| `alembic.ini` | 修改 — 配置从环境变量读取 DATABASE_URL |
| `alembic/env.py` | 确认模型导入正确（已正确） |
| `alembic/versions/` | 新增 — 初始迁移文件 |
| `app/database.py` | 可选 — 移除或标记 `init_db()` 为开发专用 |

#### 当前问题

- `alembic/versions/` 目录为空，无任何迁移脚本
- 应用启动时调用 `Base.metadata.create_all(bind=engine)` 建表（仅适合开发）
- `alembic.ini` 硬编码 `sqlite:///./freightflow.db`

#### 修改内容

1. **`alembic.ini`**：改为从环境变量读取
   ```ini
   [alembic]
   script_location = alembic
   # sqlalchemy.url 由 env.py 动态设置
   ```

2. **`alembic/env.py`**：更新为从 settings 读取 URL
   ```python
   from app.config import settings
   
   config.set_main_option("sqlalchemy.url", settings.DATABASE_URL)
   ```

3. **生成初始迁移**：
   ```bash
   alembic revision --autogenerate -m "initial baseline"
   alembic upgrade head
   ```

4. **`app/database.py`**：添加注释标记 `init_db()` 为开发专用
   ```python
   def init_db():
       """⚠️ 开发环境专用 — 生产环境使用 Alembic 迁移。"""
       import warnings
       if not settings.DEBUG:
           warnings.warn("生产环境不应调用 init_db()，请使用 Alembic")
       from .models import user, customer, order, shipment, invoice  # noqa: F401
       Base.metadata.create_all(bind=engine)
   ```

5. **`app/main.py`**：在 production 模式下跳过 `init_db()`
   ```python
   @app.on_event("startup")
   def on_startup():
       if settings.DEBUG:
           init_db()
           print("[FreightFlow] Database initialized (dev mode)")
       else:
           print("[FreightFlow] Production mode — use Alembic for migrations")
   ```

#### 验证方式

- [ ] `alembic current` 显示最新迁移版本
- [ ] `alembic upgrade head` 成功创建所有表
- [ ] 清空数据库后 `alembic upgrade head` → 所有表正确创建
- [ ] 生产模式（DEBUG=false）启动不调用 `create_all()`
- [ ] 开发模式（DEBUG=true）仍可正常工作

---

## 时间线建议

```
Day 1 (上午)    Day 1 (下午)     Day 2 (上午)      Day 2 (下午)
┌─────────────┐ ┌─────────────┐ ┌─────────────┐ ┌─────────────┐
│ TASK-1       │ │ TASK-2       │ │ TASK-5       │ │ 集成测试     │
│ 统一认证依赖   │ │ API鉴权全覆盖  │ │ Service重构   │ │ + 回归验证   │
│ (3h)         │ │ (4h)         │ │ (2h)         │ │ (2h)        │
└─────────────┘ └─────────────┘ └─────────────┘ └─────────────┘

并行任务（可在任意时间执行）：
┌─────────────┐  ┌─────────────┐  ┌─────────────┐
│ TASK-3       │  │ TASK-4       │  │ TASK-6       │
│ SECRET_KEY   │  │ 同步/异步修复  │  │ Alembic基线  │
│ (1.5h)       │  │ (2h)         │  │ (3h)         │
└─────────────┘  └─────────────┘  └─────────────┘
```

**关键路径**: TASK-1 → TASK-2（共 7h，必须串行）  
**可并行**: TASK-3、TASK-4、TASK-6 互不依赖，可与主路径并行执行  
**总工时**: ~15.5h（单人约 2 个工作日，两人可压缩到 1.5 天）

---

## 风险与注意事项

1. **TASK-1 的导入链**：修改 `security.py` 时注意循环导入问题。`security.py` 需要 import `User` model，建议延迟导入（在函数内部 import）。

2. **TASK-2 的权限粒度**：当前 `_PERMISSION_MATRIX` 已定义完整的角色-权限矩阵，直接使用即可。但需注意 `VIEWER` 角色是否有 `shipments:read` 等权限的覆盖。

3. **TASK-4 的驱动切换**：从 asyncpg 切换到 psycopg2-binary 后，需确认 PostgreSQL 连接参数兼容性（当前代码的 `connect_args` 仅对 SQLite 特殊处理，PostgreSQL 无需额外配置）。

4. **TASK-6 的数据安全**：生成初始迁移前确保开发数据库中有完整 schema。生产环境必须先 dump 现有数据再执行迁移。

5. **测试覆盖**：所有修改完成后需运行完整测试套件 `pytest`，预计涉及 `test_security.py`、`test_api.py`、`test_services.py` 需要更新。

---

## 完成标准 (Definition of Done)

- [ ] 所有 6 个 P0 问题已修复
- [ ] `pytest` 全量测试通过（0 failures, 0 errors）
- [ ] 无认证 token 访问任意业务端点 → 401
- [ ] documents 路由权限检查生效 → 低权限用户返回 403
- [ ] Alembic 迁移可独立建表，`init_db()` 仅开发模式调用
- [ ] SECRET_KEY 从环境变量读取，硬编码值被拒绝
- [ ] PostgreSQL URL 使用同步驱动前缀
- [ ] 所有路由的 import 统一从 `app.core.security` 导入认证依赖
