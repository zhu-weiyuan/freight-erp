# FreightFlow ERP - 国际物流货代管理系统

> 对标简道云ERP，专为国际物流货代行业设计的现代化管理系统 - 国际物流货代管理系统

## 功能模块

| 模块 | 功能 |
|------|------|
| **客户管理 (CRM)** | 客户资料、联系人、跟进记录、报价管理 |
| **订单管理** | 全程跟踪订单状态，多环节流转（待处理→订舱→拖车→报关→装船→到港→派送） |
| **费用结算** | 自动生成账单，支持多币种、多税率、应收应付、发票开具 |
| **货运跟踪** | 船期管理、舱位分配、装卸时间提醒 |
| **数据分析报表** | 客户维度/航线维度/利润维度统计、Top10排行、月度趋势 |
| **仪表盘** | 实时运营统计、财务概览、逾期提醒 |

## 技术栈

### 后端
- **FastAPI** + Pydantic V2 - 高性能异步 API 框架
- **SQLAlchemy 2.0** - ORM + Alembic 迁移
- **PostgreSQL 15+** - 主数据库（开发可用 SQLite）
- **Redis** - 缓存 + 消息队列
- **python-jose** + **passlib** - JWT 认证 + RBAC 权限

### 前端
- **Vue 3** + TypeScript + Vite
- **Element Plus** - UI 组件库
- **Pinia** - 状态管理
- **Axios** - HTTP 客户端
- **ECharts** - 数据可视化

## 快速启动

### 方式一：Docker Compose（推荐）

```bash
docker-compose up -d
# 后端: http://localhost:8000
# 前端: http://localhost:3000
# MinIO控制台: http://localhost:9001
```

### 方式二：本地开发

#### 后端
```bash
pip install -r requirements.txt
python -m app.main
# 访问 http://localhost:8000/docs 查看 API 文档
```

#### 前端
```bash
cd frontend
npm install
npm run dev
# 访问 http://localhost:3000
```

## 项目结构

```
freight-erp/
├── app/
│   ├── main.py              # FastAPI 入口
│   ├── config.py            # 配置管理
│   ├── database.py          # 数据库连接
│   ├── core/                # 核心模块
│   │   ├── security.py      # JWT + 密码哈希
│   │   └── permissions.py   # RBAC 权限控制
│   ├── models/              # SQLAlchemy 数据模型
│   ├── schemas/             # Pydantic 请求/响应模型
│   ├── api/v1/              # API 路由
│   │   ├── auth.py          # 认证
│   │   ├── customers.py     # 客户管理
│   │   ├── orders.py        # 订单管理
│   │   ├── shipments.py     # 货运跟踪
│   │   ├── invoices.py      # 费用结算
│   │   └── dashboard.py     # 仪表盘
│   └── services/            # 业务逻辑层
├── frontend/                # Vue 3 前端
│   ├── src/api/             # API 调用封装
│   ├── src/views/           # 页面组件
│   ├── src/stores/          # Pinia 状态管理
│   └── src/layouts/         # 布局组件
├── alembic/                 # 数据库迁移
├── docker-compose.yml
├── Dockerfile
├── requirements.txt
└── README.md
```

## API 文档

启动后端后访问 `http://localhost:8000/docs` 查看交互式 OpenAPI 文档。

## 角色权限

| 角色 | 代号 | 权限范围 |
|------|------|---------|
| 超级管理员 | super_admin | 全部权限 |
| 管理员 | admin | 除系统配置外的所有权限 |
| 销售 | sales | 客户管理、报价、查看订单 |
| 操作 | operator | 订单操作、船期、单证 |
| 财务 | finance | 费用管理、发票、报表 |
| 查看者 | viewer | 只读权限 |

## 安全注意事项

⚠️ **生产部署前必须完成：**
1. `SECRET_KEY` — 从环境变量读取，不要使用默认值（`python -c "import secrets; print(secrets.token_urlsafe(32))"`）
2. `ALLOWED_ORIGINS` — 设置前端域名白名单，不要留空
3. 数据库密码 — 修改 docker-compose.yml 中的默认密码
4. MinIO 凭证 — 修改 MINIO_ROOT_USER/MINIO_ROOT_PASSWORD

## 开发计划

### ✅ 已完成
- [x] Phase 0: 基础架构（后端 API + 前端框架）
- [x] Phase 1: MVP 核心功能（客户/订单/费用/仪表盘）
- [x] 安全修复：订单状态流转 bug / CORS 配置化 / 注册鉴权
- [x] Phase 2: 业务深化（船期管理、单证模板、WebSocket 实时通知、审计日志）
- [x] Phase 3: 智能化（数据分析报表、自动报价、AI 异常预警、多租户 B-1~B-9）
- [x] Phase 4: 生产就绪（Docker/WebSocket/lifespan/validators 质量提升）
- [x] Phase 5: 费用模板前端 + report_service 优化
- [x] Phase 6: report_service 测试补全（76%→98%）+ Vite chunk 拆分
- [x] Phase 7: 通知系统 sync wrapper 修复
- [x] Phase 8: shipment_service(100%) + credit_limit_service(96%) 测试补全
- [x] Phase 14: 汇率自动同步（多数据源 + 定时任务 + 回退机制）
- [x] Phase 15: 批量操作模块（订单批量状态流转 + 批量查询）
- [x] Phase 16: 信用限额管理
- [x] Phase 17: 数据分析报表模块（客户/航线/利润维度 + Top10排行 + 月度趋势）
- [x] Phase 18: 移动端/PWA 响应式适配
- [x] Phase 19: 订单高级搜索 + 报表导出权限控制

### 📊 项目状态
- **测试**: 511/513 pass (~98%)
- **覆盖率**: ~91%
- **状态**: Production-ready ✅

### 🔄 待推进
- [ ] Phase 20: API 文档完善（Swagger UI + OpenAPI spec 导出）
- [ ] Phase 21: 消息队列解耦（Celery 异步任务 — 邮件/通知/PDF生成）
- [ ] Phase 22: 前端 E2E 测试（Playwright/Cypress）
