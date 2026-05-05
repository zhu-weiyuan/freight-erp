# 货代 ERP 系统 — FreightFlow

国际物流与货运代理行业的综合 ERP 管理系统。

## 功能模块

| 模块 | 功能 |
|------|------|
| **客户管理 (CRM)** | 客户资料、跟进记录、报价与合同管理 |
| **订单管理** | 全程跟踪订单状态，多环节流转（接单→订舱→拖车→报关→装船→到港→派送） |
| **费用结算** | 自动生成账单，支持多币种、多税率、应收应付 |
| **船期/航班管理** | 船期维护、舱位分配、装卸时间提醒 |
| **单证管理** | 提单、报关单自动生成与归档 |
| **数据分析** | 实时运营统计、多维度报表（客户/航线/利润） |
| **多角色协作** | 销售/操作/财务权限分级 |

## 技术栈

- **后端**: Python FastAPI + SQLAlchemy + SQLite/PostgreSQL
- **前端**: Vue 3 + Element Plus + Vite
- **部署**: Docker + Nginx

## 快速启动

```bash
pip install -r requirements.txt
python app/main.py
# 访问 http://localhost:8000
```

## 项目结构

```
freight-erp/
├── app/
│   ├── main.py              # FastAPI 入口
│   ├── config.py            # 配置管理
│   ├── database.py          # 数据库连接
│   ├── models/              # SQLAlchemy 数据模型
│   │   ├── customer.py      # 客户
│   │   ├── order.py         # 订单
│   │   ├── shipment.py      # 货运
│   │   ├── invoice.py       # 发票/账单
│   │   └── user.py          # 用户/角色
│   ├── routes/              # API 路由
│   ├── services/            # 业务逻辑
│   ├── static/              # 静态资源
│   └── templates/           # HTML 模板
├── tests/                   # 测试
├── requirements.txt
└── README.md
```
