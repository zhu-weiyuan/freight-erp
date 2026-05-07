# FreightFlow ERP — PM 项目日志

## 项目概览
- **技术栈：** FastAPI + SQLAlchemy + SQLite → PostgreSQL | Vue 3 + TS + Element Plus | Docker Compose
- **路径：** `C:\Users\Administrator\.openclaw\workspace\freight-erp`
- **文件数：** ~75（后端 42 / 前端 25 / 配置 8）

---

## Phase 0 + Phase 1 — MVP ✅ (2026-05-05)

### 完成功能
- JWT 认证 + RBAC 5角色权限（super_admin/admin/sales/operator/finance/viewer）
- 客户 CRUD + 联系人 + 跟进记录
- 订单 CRUD + 12状态有向图状态机
- 货运跟踪 + 船期管理（后端 API）
- 发票/费用结算（应收应付 + 多币种 + 自动计税）
- 仪表盘（统计卡片 + 财务概览 + 逾期预警）
- WebSocket ConnectionManager（按用户分发）
- PDF 生成器（提单 + 发票）
- Celery 定时任务（逾期检查 + 截关提醒）
- Docker Compose（PG/Redis/MinIO/Backend/Frontend）

### 安全修复 (2026-05-05)
1. 🔴 订单状态流转绕过校验 → 改为 `OrderService.transition_status()`
2. 🔴 CORS `["*"]` → `settings.ALLOWED_ORIGINS` 配置化
3. 🔴 注册无鉴权 → `has_permission("users:create")` + 角色限制
4. 🟡 JWT Header 未读取 → `authorization: Header(None)`（根因！所有认证 API 返回 401）
5. 🟡 bcrypt Windows 不兼容 → `pbkdf2_sha256`
6. 🟡 模型导入路径错误 → 统一从 `models/` 而非 `database` 导入

### 测试
- 12 tests, all pass (test_api.py:8 + test_security.py:4)

---

## Phase 2 规划（待执行）

| 模块 | 优先级 | 状态 |
|------|--------|------|
| A: 船期管理前端 | P0 | ⬜ |
| D: 发票管理前端补齐 | P0 | ⬜ |
| B: 单证模板 & PDF 增强 | P1 | ⬜ |
| C: WebSocket 实时通知 | P1 | ⬜ |
| E: 审计日志前端 | P2 | ⬜ |
| F: 测试补全 (≥60% coverage) | 贯穿 | ⬜ |

### PM 审查意见
- MVP 完成度 ~80%，核心业务链路（认证→客户→订单→仪表盘）已闭环
- 前后端不对齐：Shipment/Invoice 后端就绪但前端缺失
- 建议排期 6 周，A+D 先行（Week 1-3），B/C 并行（Week 2-5）

---

## Phase 2 进度

| 模块 | 优先级 | 状态 |
|------|--------|------|
| A: 船期管理前端 | P0 | ✅ ScheduleList.vue + 路由 |
| D: 发票管理前端补齐 | P0 | ✅ InvoiceList.vue + 路由 |
| B: 单证模板 & PDF 增强 | P1 | ✅ 中英文PDF/4模板/CRUD API/7测试 |
| C: WebSocket 实时通知 | P1 | ✅ 前端铃铛+后端广播+自动重连 |
| E: 审计日志前端 | P2 | ✅ 审计模型/API/前端页面/权限控制 |
| F: 测试补全 (≥60% coverage) | 贯穿 | ✅ 74% (+1pts), audit 92%, models 100% |

## Phase 5 — 前端补全进行中 (2026-05-07)

### P1: 费用模板前端 ✅ (commit c4d56ba)
- `ChargeTemplateList.vue`: 完整 CRUD + 搜索/分类筛选 + 启停用切换
- 应用模板对话框: 选择模板 → 预览费用明细 → 调用 API 生成发票行
- `modules.ts`: 6 个新 API 函数 (list/create/update/delete/categories/apply)
- 路由注册 `/charge-templates` + MainLayout "费用模板"菜单项 (PriceTag icon)
- 前端构建验证: vite build 成功, ChargeTemplateList 12KB

---

## Phase 4 — 质量提升 ✅ (2026-05-07)

### P0 修复
| # | 问题 | 状态 | Commit |
|---|------|------|--------|
| P0-1 | Docker Compose asyncpg → psycopg2 不匹配 | ✅ | `a20b946` |
| P0-2 | Dockerfile --reload 生产模式 | ✅ | `a20b946` |
| P0-3 | WebSocket 死连接清理 | ✅ | `a20b946` |

### P1 修复
- main.py: `on_event("startup")` → `lifespan` 上下文管理器 (消除 DeprecationWarning)
- main.py: 健康检查增强 — 数据库连通性验证

### 测试提升
| 模块 | 前 | 后 |
|------|---|---|
| exchange_rate_service.py | 66% | **100%** |
| tasks.py | 0% | **83%** |
| validators.py | 64% | **100%** |
| shipment_service.py | 62% | 71% |
| invoice_service.py | 85% | 98% |
| **总计** | **83%** | **85%** |
- 新增测试文件：`test_exchange_rate_service.py`(28) + `test_tasks.py`(7) + `test_validators.py`(20)
- 总测试数：158 → **221** (+63)

### 变更记录

### 2026-05-06 (第四次推进)
- [B-4/B-5 完成] API层 + Service层多租户隔离 ✅
  - 所有API路由使用 tenant_aware_query() 替代 db.query()
  - 创建操作自动注入 tenant_id (inject_tenant_on_create)
  - Service层(order/customer/charge_template)同步适配
  - Dashboard添加 _tenant_filter 处理聚合查询
  - 108 tests pass, zero regressions
  - Commit: `cf0c237`
- [已完成] B-6: 租户管理 CRUD API ✅ (commit 518035f)
- [已完成] B-9: 多租户隔离测试 ✅ 6/6 pass (commit a28c5b4)
- [已完成] B-7: 租户管理前端 ✅ TenantList.vue + API + 路由 + 菜单 (commit c82693b)
- [已完成] 注册流程改造 ✅ SelfRegister schema + /auth/self-register + 5测试 (commit 09fe867)
- [已完成] 测试补全 ✅ RBAC矩阵(26) + 订单生命周期(10) (commit 46dc55d)
- [测试] 158/158 pass, zero failures! (从57增长到158)

### 2026-05-06 (第三次推进)
- [B 模块审查] 小朱已完成 B-1/B-2/B-3/B-8 + conftest 更新
  - 测试：88/111 pass，零回归（23 个预存失败不变）
  - `tenants.py` API 写到一半被中断，文件未保存
  - B-4/B-5（Service/API 层适配）未开始
  - B-6（租户管理 API）未完成
  - B-7（前端）/ B-9（隔离测试）未开始

### 2026-05-06 (第二次推进)
- [A-2~A-8 完成] 小朱交付报表前端全部页面 ✅
  - Commit: `17b9959`
  - 13 个 API 函数 + 5 个 Vue 页面 + 5 条路由 + 菜单项
- [B-1 准备] 创建 `B1_TASK_SPEC.md` 详细任务规格
  - Tenant 模型 + 10 张表加 tenant_id
  - 验收标准 + 注意事项已定义
- [待做] A-9 E2E 验证、B-1 启动

### 2026-05-06
- [Phase 3B+] 大哥确认方案，直接开干
- [A-1 完成] Excel 导出 API 全部修复，18/18 报表测试通过
  - 修复 UTF-8 文件名编码（`urllib.parse.quote`）
  - 修复 ValueError 未捕获导致 500（改为 HTTP 400）
  - 修复测试侧 6 个 bug（import io、openpyxl cell 访问、状态码断言）
- [PM_LOG] Phase 3B+ 启动状态更新
- [B-3 设计] MULTI_TENANT_DESIGN.md 评审通过，设计完整可执行
- [全量测试] 88/111 pass，23 个预存失败（credit_limits + exchange_rates）

### 2026-05-05
- [创建] 项目初始化，Phase 0 + Phase 1 MVP 完成（75 文件）
- [修复] 安全审查后 6 个 bug 全部修复
  - 🔴 订单状态流转绕过校验 → `OrderService.transition_status()`
  - 🔴 CORS `["*"]` → `settings.ALLOWED_ORIGINS` 配置化
  - 🔴 注册无鉴权 → `has_permission("users:create")` + 角色限制
  - 🟡 JWT Header 未读取 → `authorization: Header(None)`（根因！）
  - 🟡 bcrypt Windows 不兼容 → `pbkdf2_sha256`
  - 🟡 模型导入路径错误 → 统一从 `models/` 导入
- [校验] Schema 输入约束：OrderItem(quantity>0, weight≥0), InvoiceLine(amount≥0), PaymentRecord(amount>0)
- [测试] 11/11 pass, 覆盖率 baseline 66%
- [前端] Phase 2 模块 A+D 完成：ScheduleList.vue + InvoiceList.vue + 路由配置

### 2026-05-05 (心跳自主推进)
- [Phase 2B] 单证模板 & PDF 增强 ✅
  - `pdf_generator.py` 重写：reportlab platypus 框架，支持中英文（SimHei）
  - 4种模板：Bill of Lading / Packing List / Customs Declaration / Commercial Invoice
  - `documents.py` API：CRUD + generate + generate-and-save + download + confirm/archive
  - `schemas/document.py`：DocumentCreate/Update/Response + GeneratePDFRequest/Response
  - 7个测试用例（中英文提单、装箱单、发票、报关委托书、错误处理）
- [覆盖率] 63% → 73% (+10pts), pdf_generator 93%
- [前端] DocumentsList.vue + 路由（单证管理列表/生成/下载/确认/归档）

### 2026-05-05 (心跳自主推进 #2)
- [Phase 2C] WebSocket 实时通知 ✅
  - `core/notifications.py`: 通知服务，订单/发票/货运/单证/系统 5种事件类型
  - `orders.py` 集成：创建订单 + 状态变更自动推送 WebSocket 通知
  - `documents.py` 集成：PDF 生成后推送通知
  - `composables/useWebSocket.ts`: 前端 WS 管理，指数退避重连(1s→30s)
  - `components/NotificationBell.vue`: 铃铛图标 + 未读徽章 + 下拉面板 + 全部已读
  - `MainLayout.vue`: 集成 NotificationBell + 新增菜单项（船期/发票/单证）
- [测试] 18/18 pass ✅
- [待做] 覆盖率 ≥80%、Git 初始化

### 2026-05-05 (心跳自主推进 #3)
- [Phase 2E] 审计日志系统 ✅
  - `models/audit.py`: AuditLog 模型 + AuditAction 枚举
  - `schemas/audit.py`: AuditLogResponse / AuditLogListResponse / AuditFilter
  - `api/v1/audit.py`: 查询 API（分页 + 按用户/操作/资源类型/时间范围筛选）
  - `core/permissions.py`: 新增 audit:* (super_admin) 和 audit:view (admin) 权限
  - `views/audit/AuditLog.vue`: 前端审计日志页面，支持过滤 + 分页 + 操作标签
  - 路由注册 + MainLayout 菜单项（DocumentCopy 图标）
- [测试] test_audit.py: 7 个测试用例全部通过 ✅
- [conftest.py] 新增 db_session + admin_user fixtures
- [总测试] 25/25 pass ✅, 覆盖率 74%

---

## Phase 3A — 生产就绪准备 ✅ (2026-05-06)

### 修复的 6 个 P0 问题

| # | 问题 | 状态 | Commit |
|---|------|------|--------|
| P0-1 | 同步/异步架构冲突 | ✅ | `ef92ae2` |
| P0-2 | Service 层被路由绕过 | ✅ | `0d6ae8d` |
| P0-3 | API 认证缺失（24个端点） | ✅ | `704317f` |
| P0-4 | `_get_current_user` 重复定义 | ✅ | `704317f` |
| P0-5 | 硬编码 SECRET_KEY | ✅ | `e87a7cd` |
| P0-6 | Alembic 没有迁移基线 | ✅ | `999c179` |

### 详细修复记录

**TASK-1: 统一认证依赖** (`704317f`)
- 新建 `app/core/security.py`：统一的 `get_current_user` 依赖
- 重写 `permissions.py`：`require_permission()` 使用正确的 `Depends(get_current_user)`
- 删除错误的 `get_current_active_user(token: str)` 函数
- 所有路由统一从 `core.security` 导入认证依赖

**TASK-2: API 鉴权全覆盖** (`704317f`)
- orders.py：list/create/get/update/status 全部添加权限检查
- customers.py：CRUD + contacts + follow-ups 全部添加权限检查
- invoices.py：list/create/get/update/payment/issue 全部添加权限检查
- dashboard.py：仅需认证（get_current_user），不需特定权限
- shipments.py：schedules + shipments 全部添加权限检查
- documents.py：CRUD + generate + download + confirm/archive 全部添加权限检查

**TASK-3: SECRET_KEY 环境变量化** (`e87a7cd`)
- config.py 添加生产环境警告 + 密钥长度校验
- DEBUG=false 时使用默认 key 会触发 RuntimeWarning

**TASK-4: 同步/异步架构修复** (`ef92ae2`)
- database.py 移除未使用的 asyncpg/AsyncSession 导入
- `.env.example` 改为 `postgresql://`（去掉 asyncpg）
- requirements.txt：asyncpg → psycopg2-binary

**TASK-5: Service 层重构** (`0d6ae8d`)
- orders.py::create_order 改用 OrderService.create_order()
- 删除重复的 `_generate_order_no()` 函数

**TASK-6: Alembic 迁移基线** (`999c179`)
- alembic.ini：sqlalchemy.url 改为动态读取
- alembic/env.py：从 settings.DATABASE_URL 动态配置
- 生成初始迁移 `001_initial_baseline`
- main.py：生产模式跳过 init_db()

### 测试修复 (`53e2fa1`)
- conftest.py：改用临时文件数据库，避免 in-memory DB 连接隔离问题
- test_documents.py：所有测试添加认证 header
- admin_user fixture：复用已有用户，避免 UNIQUE constraint 冲突
- **57/57 tests pass ✅**

---

## Phase 3B+ 任务拆解 (2026-05-06)

- [规划] Phase 3B+ 三大模块评估拆解完成
  - P1 报表模块（~23.5h）— 后端已就绪，差 Excel 导出 + 前端页面
  - P2 多租户支持（~32h）— 全栈改造，越晚做成本越高
  - P3 移动端/PWA（~26h）— 纯前端，可最后做
  - 总工时 ~81.5h，排期 3 周
  - 详细任务拆解见 `PHASE_3B_TASKS.md`
- [已确认] 多租户隔离方案：Row-Level Security（应用层）
  - 详细设计见 `MULTI_TENANT_DESIGN.md`
  - 核心：`tenant_query()` 自动过滤 + JWT 注入 tenant_id + ContextVar 上下文
- [已完成] A-1：Excel 导出 API ✅
  - `reports.py` + `report_service.py` 完整实现（4 种报表 + openpyxl 样式）
  - Bug 修复：UTF-8 文件名编码（`urllib.parse.quote` 替代错误的 encode/decode）
  - Bug 修复：Unsupported report type 捕获 ValueError → HTTP 400
  - 18/18 report tests pass ✅
- [已完成] A-2~A-8：报表前端全部完成 ✅
  - A-2: `modules.ts` 新增 13 个函数（8 查询 + 1 导出）
  - A-3: `ReportList.vue` — 4 张报表卡片 + 日期筛选 + Excel 导出
  - A-4: `CustomerRevenue.vue` — 汇总卡片 + 柱状图 + 数据表格
  - A-5: `RouteVolume.vue` — 柱状图(收入) + 饼图(货量) + 表格
  - A-6: `ProfitAnalysis.vue` — 维度切换 + 对比柱状图 + 利润率折线
  - A-7: `MonthlySummary.vue` — 多系列趋势图 + 表格
  - A-8: 5 条路由 + MainLayout "数据分析"菜单项
  - Commit: `17b9959`
- [待做] A-9：E2E 验证（需启动前端 dev server）
- [已完成] B-1：Tenant 模型 + 各表加 tenant_id ✅
  - `tenant.py` 模型：TenantStatus/TenantPlan + 配额默认值
  - User 加 `tenant_id` + `is_tenant_admin` + 关系
  - 10 张业务表加 `tenant_id` ForeignKey
  - `__init__.py` 导出 Tenant/TenantStatus/TenantPlan
- [已完成] B-2：Alembic 迁移 ✅
  - `002_add_multi_tenant.py`：创建 tenants 表 + 默认租户 + 所有表加 tenant_id
  - 存量数据 backfill tenant_id=1
- [已完成] B-3（核心）：数据隔离层 ✅
  - `core/tenant.py`：ContextVar 上下文 + `tenant_aware_query()` + `inject_tenant_on_create()`
  - `TenantMiddleware`：从 JWT 提取 tenant_id 注入上下文
  - super_admin 跨租户查询支持
- [已完成] B-8：JWT payload 扩展 ✅
  - 登录返回 tenant_id + is_tenant_admin
- [已完成] conftest.py 更新 ✅
  - default_tenant/admin_user fixtures 关联 tenant_id
- [已完成] B-4：API 层全部使用 tenant_aware_query ✅ (commit cf0c237)
- [已完成] B-5：Service 层(order/customer/charge_template) 适配 tenant_aware_query ✅ (commit cf0c237)
- [未完成] B-6：租户管理 API（tenants.py 写到一半被中断）
- [未完成] B-7：租户管理前端
- [未完成] B-9：多租户隔离测试
- [风险] 报表 service 层 N+1 查询需优化
- [风险] 多租户改造会影响现有测试（需同步更新 conftest fixtures）
- [已有问题] 23 个预存测试失败（credit_limits: 字段名错误; exchange_rates: 缺 auth header）
