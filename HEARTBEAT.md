# FreightFlow ERP — 项目心跳检查清单

## 当前状态 (2026-05-08)
- **Phase:** 12 完成（通知桥接 + 搜索修复）
- **测试:** 401 pass, ~89% coverage
- **最新提交:** `bbaaff9`

## 下次运行检查项
- [ ] git status / git log — 确认无未提交变更
- [ ] python -m pytest tests/ — 确认全部通过
- [ ] 从待做清单选 1-2 项实施
- [ ] 提交后更新 PM_LOG.md

## 剩余待做（按优先级）
### P0 — 核心功能补全
- [ ] 移动端 API 适配增强（已有基础版，需补充更多精简接口）

### P1 — 业务逻辑完善
- [x] WebSocket 通知与持久化通知联动 ✅ (Phase 12)
- [ ] 前端 E2E 测试（Playwright/Cypress）

### P2 — 后续迭代
- [ ] MinIO 对象存储集成
- [ ] 数据库连接池调优
- [ ] 数据导出权限控制

## Heartbeat State
```json
{
  "lastRun": "2026-05-08T20:11:00+08:00",
  "lastPhase": 12,
  "lastTestCount": 401,
  "lastCoverage": "~89%"
}
```
