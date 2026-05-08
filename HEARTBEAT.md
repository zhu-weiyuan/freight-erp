# FreightFlow ERP — 项目心跳检查清单

## 当前状态 (2026-05-08)
- **Phase:** 10 完成（全局搜索 + 配额管理）
- **测试:** 322 pass, ~88% coverage
- **最新提交:** `5ebe810`

## 下次运行检查项
- [ ] git status / git log — 确认无未提交变更
- [ ] python -m pytest tests/ — 确认全部通过
- [ ] 从待做清单选 1-2 项实施
- [ ] 提交后更新 PM_LOG.md

## 剩余待做（按优先级）
### P0 — 核心功能补全
- [ ] 移动端 API 适配增强（已有基础版，需补充更多精简接口）

### P1 — 业务逻辑完善
- [ ] 前端 E2E 测试（Playwright/Cypress）
- [x] ~~搜索/全文检索功能~~ ✅ Phase 10
- [x] ~~配额强制执行 (max_users / max_orders_per_month)~~ ✅ Phase 10
- [ ] 订单状态变更的自动提醒（船期到期、截关提醒）
- [ ] 汇率管理前端页面

### P2 — 后续迭代
- [ ] MinIO 对象存储集成
- [ ] 数据库连接池调优
- [ ] 数据导出权限控制

## Heartbeat State
```json
{
  "lastRun": "2026-05-08T10:45:00+08:00",
  "lastPhase": 10,
  "lastTestCount": 322,
  "lastCoverage": "~88%"
}
```
