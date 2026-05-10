# FreightFlow ERP — 项目心跳检查清单

## 当前状态 (2026-05-11)
- **Phase:** 20 完成（数据库连接池监控 + MinIO/S3 对象存储集成）
- **测试:** 510 pass, 3 failed (pre-existing rate limit), 1 skipped (~92% coverage, +26 new tests)
- **最新提交:** `25f1e92`

## 下次运行检查项
- [ ] git status / git log — 确认无未提交变更
- [ ] python -m pytest tests/ — 确认全部通过
- [ ] 从待做清单选 1-2 项实施
- [ ] 提交后更新 PM_LOG.md

## 剩余待做（按优先级）
### P0 — 核心功能补全
- [x] 单证管理模块 ✅ (Phase 2+: CRUD/自动生成/PDF/批量)
- [x] 数据分析报表 ✅ (Phase 17: 6种报表 + Excel/CSV导出)
- [x] 移动端 API 适配 ✅ (Phase 3C: PWA/响应式/移动端接口)

### P1 — 业务逻辑完善
- [x] 订单状态变更自动提醒 ✅ (Phase 18: 滞留预警 + 桥接通知)
- [x] 费用模板系统 ✅ (Phase 5: CRUD + 批量应用)
- [x] 汇率管理模块 ✅ (Phase 14: 多源同步 + 回退)
- [x] 信用额度检查与预警 ✅ (Phase 8: 服务层 + 定时任务)

### P2 — 前端与部署
- [x] Vue 3 + Element Plus 前端 ✅ (Phase 0-5)
- [x] Docker 部署配置 ✅ (Phase 16: 多阶段构建/非root/HEALTHCHECK)
- [x] Nginx 反向代理配置 ✅ (Phase 16: SSL/限流/WebSocket/CSP)

### P2 — 后续迭代
- [ ] 前端 E2E 测试（Playwright/Cypress）
- [x] MinIO 对象存储集成 ✅ (Phase 20: 统一抽象层/自动fallback/预签名URL)
- [x] 数据库连接池调优 ✅ (Phase 20: pool监控/慢查询日志/配置校验)
- [x] 数据导出权限控制 ✅ (Phase 19: reports:export 按角色细粒度)
- [x] 审计日志前端页面 ✅ (已有 AuditLog.vue + API, Phase 10+)
- [x] 订单高级搜索 ✅ (Phase 19: 多条件组合/日期范围/运输方式/贸易条款)

## Heartbeat State
```json
{
  "lastRun": "2026-05-11T00:24:00+08:00",
  "lastPhase": 20,
  "lastTestCount": 510,
  "lastCoverage": "~92%"
}
```
