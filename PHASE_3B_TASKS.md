# Phase 3B+ 任务拆解

> **编制**: 小策 (PM)
> **日期**: 2026-05-06
> **前置条件**: Phase 3A 完成（6个P0修复，57/57测试通过）

---

## 优先级排序

| 排序 | 模块 | 理由 |
|------|------|------|
| **P1** | 📊 报表模块 | 后端 API/Service/Model 已就绪，只差 Excel 导出 + 前端页面。投入产出比最高 |
| **P2** | 🏢 多租户 | 架构改造影响面大，但越晚做成本越高 |
| **P3** | 📱 移动端/PWA | 纯前端工作，可最后做，不影响核心业务 |

---

## 模块 A：报表模块（~23.5h）

**现状**: 后端 80% 已完成
- ✅ `app/api/v1/reports.py` — 4 个报表 API
- ✅ `app/services/report_service.py` — 客户收入/航线货量/利润分析/月度汇总
- ✅ `app/models/report.py` + `app/schemas/report.py`
- ✅ `echarts` + `vue-echarts` 已在 `package.json`

| 任务 | 内容 | 预估 |
|------|------|------|
| A-1 | Excel 导出 API — `GET /reports/export/{type}`，openpyxl 生成 .xlsx | 4h |
| A-2 | 前端 API 对接 — `api/modules.ts` 添加 reports 接口 | 1h |
| A-3 | 报表主页 — `views/reports/ReportList.vue`：类型卡片 + 日期筛选 | 3h |
| A-4 | 客户收入报表 — `CustomerRevenue.vue`：表格 + 柱状图 | 3h |
| A-5 | 航线货量报表 — `RouteVolume.vue`：表格 + 饼图 | 3h |
| A-6 | 利润分析报表 — `ProfitAnalysis.vue`：多维度切换 + 折线图 | 4h |
| A-7 | 月度汇总 — `MonthlySummary.vue`：趋势图 + 数据卡片 | 3h |
| A-8 | 路由 + 菜单注册 | 0.5h |
| A-9 | 报表测试 | 2h |

---

## 模块 B：多租户支持（~32h）

| 任务 | 内容 | 预估 |
|------|------|------|
| B-1 | Tenant 模型设计 — `models/tenant.py` + 各表加 `tenant_id` | 3h |
| B-2 | Alembic 迁移 — tenant 迁移脚本 + 存量数据默认租户 | 3h |
| B-3 | 数据隔离 — row-level security：BaseQuery 自动注入 tenant_id | 6h |
| B-4 | API 层 tenant context — 从 JWT/Header 提取 tenant_id | 4h |
| B-5 | Service 层适配 — 所有 Service 接收 tenant_id | 4h |
| B-6 | 租户管理 API — `api/v1/tenants.py`：CRUD + 成员管理 | 3h |
| B-7 | 租户管理前端 — TenantList + TenantDetail | 3h |
| B-8 | 认证流程改造 — JWT payload 加 tenant_id | 2h |
| B-9 | 多租户数据隔离测试 | 4h |

---

## 模块 C：移动端/PWA（~26h）

| 任务 | 内容 | 预估 |
|------|------|------|
| C-1 | 响应式布局改造 — 侧边栏抽屉式 + 表格卡片模式 | 6h |
| C-2 | PWA 配置 — vite-plugin-pwa + manifest.json + service worker | 4h |
| C-3 | 离线支持 — 核心页面离线缓存 + 网络恢复同步 | 4h |
| C-4 | 触摸交互优化 — 下拉刷新 + 长按菜单 + 按钮≥44px | 3h |
| C-5 | 移动端组件 — MobileNav + MobileCard | 3h |
| C-6 | 通知推送 — Web Push API | 3h |
| C-7 | 跨设备测试 — iOS Safari / Android Chrome / 微信 | 3h |

---

## 排期

```
Week 1 (5/7-5/11)     Week 2 (5/12-5/18)     Week 3 (5/19-5/25)
┌──────────────────┐  ┌──────────────────┐  ┌──────────────────┐
│ 模块A: 报表模块   │  │ 模块B: 多租户     │  │ 模块B续 + C启动   │
│ A-1~A-9          │  │ B-1~B-8          │  │ B-9 + C-1~C-4    │
│ ~23.5h           │  │ ~22h             │  │ ~16h             │
└──────────────────┘  └──────────────────┘  └──────────────────┘
                                            ┌──────────────────┐
                                            │ 模块C: PWA收尾    │
                                            │ C-5~C-7 ~10h     │
                                            └──────────────────┘
```

**总工时**: ~81.5h（单人约 2.5~3 周）

---

## 风险

| 风险 | 等级 | 应对 |
|------|------|------|
| 多租户数据隔离 | 🔴 高 | 先写隔离测试再改代码；建议 row-level 而非 schema 隔离 |
| 报表查询性能 | 🟠 中 | 当前 N+1 查询，数据量大时需优化为聚合 SQL |
| 多租户影响现有测试 | 🟠 中 | conftest.py fixtures 需同步更新 |
| PWA 浏览器兼容 | 🟡 低 | Service Worker 降级策略 |
| Excel 大数据量 | 🟡 低 | 超过 1 万行用 openpyxl write_only 模式 |

---

## 关键依赖

```
报表模块（独立）→ 完成后可立即演示业务价值
多租户（依赖 Alembic 基线 ✅）→ 改造期间冻结 Model 层
PWA（依赖前端架构稳定）→ 多租户改完后再做
```
