# FreightFlow ERP — 全面问题诊断报告

> **编制**: 小策 (PM)
> **日期**: 2026-05-07
> **测试**: 237 passed, 0 failed
> **前端构建**: ❌ 失败

---

## P0 — 必须立即修复（阻塞开发/部署）

### 1. 前端构建失败：vue-tsc 版本不兼容

- **问题**: `vue-tsc ^1.8.0` 与 Vue 3.5 + TypeScript 5.5+ 不兼容，`npm run build` 直接报错 `Search string not found`
- **影响**: 前端无法构建生产包，无法部署
- **修复**: 升级 `vue-tsc` 到 `^2.0`，或降级 TypeScript 到 `^5.3.0`
  ```bash
  cd frontend
  npm install vue-tsc@^2.0.0 --save-dev
  ```

### 2. Alembic 迁移 revision 不匹配

- **问题**: `001_initial_baseline.py` 的 `revision = '001_initial'`，但 `002_add_multi_tenant.py` 的 `down_revision = '001_initial_baseline'`。两者不一致，`alembic upgrade head` 会报 `KeyError`
- **影响**: 新环境无法通过 Alembic 初始化数据库，必须靠 `create_all()` 绕过
- **修复**: 统一 revision ID。改 `002` 的 `down_revision` 为 `'001_initial'`（推荐），或改 `001` 的 `revision` 为 `'001_initial_baseline'`
  ```python
  # 002_add_multi_tenant.py 第15行改为：
  down_revision: Union[str, None] = '001_initial'
  ```

### 3. 前端页面不渲染（router-view 被当原生 HTML）

- **问题**: Vue 的 `<router-view>` 被浏览器当成普通 HTML 元素处理，MainLayout 无法挂载，页面白屏
- **影响**: 用户无法使用前端，所有页面空白
- **根因**: Service Worker 缓存了旧版 JS，新注册的全局组件未生效
- **修复**:
  1. 在 `main.ts` 中显式注册 `RouterView` 和 `RouterLink`（已做）
  2. 在 SW 注册时加版本号，或在开发环境禁用 SW
  3. 添加 `main.ts` 中 SW 注册前的环境判断：`if (import.meta.env.PROD && 'serviceWorker' in navigator)`

---

## P1 — 建议上线前修复

### 4. main.py 同时使用 `on_event` 和 `lifespan`

- **问题**: `app/main.py` 同时存在 `@app.on_event("startup")` 和 `lifespan` 上下文管理器，行为不可预测
- **影响**: 启动逻辑可能执行两次或不执行
- **修复**: 删除 `on_event` 块，统一使用 `lifespan`

### 5. 未使用的导入（~18 处）

- **问题**: 多个文件存在未使用的导入，增加 bundle 体积和代码噪音
- **影响**: 代码质量，不影响功能
- **涉及文件**:
  - `app/api/v1/auth.py` — `Optional`
  - `app/api/v1/customers.py` — `get_current_user`（通过 permissions 间接使用）
  - `app/api/v1/dashboard.py` — `Optional`, `Shipment`
  - `app/api/v1/reports.py` — `get_current_tenant_id`
  - `app/models/audit.py` — `datetime`
  - `app/models/report.py` — `relationship`
  - `app/services/credit_limit_service.py` — `List`
  - `app/utils/currency.py` — `date`, `Optional`
  - 还有 6+ 处
- **修复**: 用 `ruff` 或 `flake8` 一键清理

### 6. Pydantic v2 废弃 class-based Config（22 个警告）

- **问题**: 所有 Schema 文件使用 `class Config: from_attributes = True`，Pydantic v2 已废弃，应改用 `model_config = ConfigDict(from_attributes=True)`
- **影响**: 当前不影响功能，Pydantic v3 会彻底移除
- **涉及文件**: 12 个 Schema 文件（user/customer/order/shipment/invoice/document/audit/charge_template/exchange_rate/credit_limit/tenant/report）
- **修复**: 全局替换 `class Config:` → `model_config = ConfigDict(...)`

### 7. `on_event("startup")` 废弃警告

- **问题**: FastAPI 已废弃 `on_event`，推荐 `lifespan`
- **影响**: 未来 FastAPI 版本会移除支持
- **修复**: 合并到 P0-4 一起处理

---

## P2 — 后续迭代优化

### 8. 前端 SW 在开发环境不应激活

- **问题**: `main.ts` 无条件注册 Service Worker，开发环境导致缓存问题
- **影响**: 开发者修改代码后页面不更新，需手动清缓存
- **修复**: 加环境判断 `if (import.meta.env.PROD)`

### 9. 数据库路径使用相对路径

- **问题**: `config.py` 的 `DATABASE_URL = sqlite:///./freightflow.db`，CWD 不同时数据库文件位置不同
- **影响**: 不同启动方式可能连接到不同数据库
- **修复**: 改为绝对路径或使用环境变量

### 10. seed.py 不创建 Tenant

- **问题**: seed 脚本只创建用户不创建租户，新环境部署后登录报错（`tenant_id` 为 null）
- **影响**: 首次部署体验差
- **修复**: seed 脚本中加入创建默认租户 + 关联用户的逻辑

### 11. Alembic 迁移脚本 silently skip 错误

- **问题**: `002_add_multi_tenant.py` 的 upgrade 函数中 `except Exception: pass`，隐藏了真实的迁移错误
- **影响**: 迁移失败时无法发现问题
- **修复**: 改为 `except OperationalError` 只捕获 "table not exists" 类错误，其他异常应抛出

### 12. `_reset_db.py` 临时文件未清理

- **问题**: 项目根目录留有 `_reset_db.py` 和 `_screenshot.py` 调试脚本
- **影响**: 代码仓库不干净
- **修复**: 删除这些临时文件，加入 `.gitignore`

---

## 测试覆盖总结

| 模块 | 测试数 | 状态 |
|------|--------|------|
| test_api | 8 | ✅ |
| test_audit | 7 | ✅ |
| test_charge_templates | 13 | ✅ |
| test_credit_limits | 12 | ✅ |
| test_customers | 7 | ✅ |
| test_documents | 7 | ✅ |
| test_exchange_rate_service | 24 | ✅ |
| test_exchange_rates | 11 | ✅ |
| test_invoices | 10 | ✅ |
| test_order_lifecycle | 10 | ✅ |
| test_rbac | 26 | ✅ |
| test_reports | 32 | ✅ |
| test_security | 3 | ✅ |
| test_self_register | 5 | ✅ |
| test_services | 14 | ✅ |
| test_tasks | 6 | ✅ |
| test_tenant_isolation | 6 | ✅ |
| test_validators | 26 | ✅ |
| **总计** | **237** | **✅ 全通过** |

---

## 建议执行顺序

1. **P0-1** → vue-tsc 升级（5 分钟）
2. **P0-2** → Alembic revision 修复（2 分钟）
3. **P0-3** → 前端 SW 修复 + router-view 显式注册（10 分钟）
4. **P1-4** → main.py lifespan 统一（10 分钟）
5. **P1-5** → 未使用导入清理（5 分钟，ruff auto-fix）
6. **P1-6** → Pydantic Config 迁移（15 分钟，全局替换）
7. P2 项按优先级排后

**总工时预估: ~1h**
