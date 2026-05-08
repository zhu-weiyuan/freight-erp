# FreightFlow ERP — 项目心跳检查清单

## 当前状态 (2026-05-08)
- **Phase:** 11 完成（通知中心持久化 + API + 前端）
- **测试:** 339 pass, ~89% coverage
- **最新提交:** `c796f05`

## 下次运行检查项
- [ ] git status / git log — 确认无未提交变更
- [ ] python -m pytest tests/ — 确认全部通过
- [ ] 从待做清单选 1-2 项实施
- [ ] 提交后更新 PM_LOG.md

## 剩余待做（按优先级）
### P0 — 核心功能补全
- [ ] 移动端 API 适配增强（已有基础版，需补充更多精简接口）

### P1 — 业务逻辑完善
- [ ] WebSocket 通知与持久化通知联动（创建 WebSocket 消息时自动写入 Notification 表）
- [ ] 前端 E2E 测试（Playwright/Cypress）

### P2 — 后续迭代
- [ ] MinIO 对象存储集成
- [ ] 数据库连接池调优
- [ ] 数据导出权限控制

## Heartbeat State
```json
{
  "lastRun": "2026-05-08T16:34:00+08:00",
  "lastPhase": 11,
  "lastTestCount": 339,
  "lastCoverage": "~89%"
}
```
