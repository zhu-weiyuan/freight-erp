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
| E: 审计日志前端 | P2 | ⬜ |
| F: 测试补全 (≥60% coverage) | 贯穿 | 🔄 73%, pdf_generator 93% |

## 变更记录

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
- [待做] Phase 2E (审计日志前端)、覆盖率 ≥80%、Git 初始化
