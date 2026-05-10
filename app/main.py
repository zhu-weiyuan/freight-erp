"""FreightFlow ERP — FastAPI 主应用。"""
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, WebSocket
from fastapi.middleware.cors import CORSMiddleware

from .config import settings
from .database import init_db
from .api.v1 import auth, customers, orders, shipments, invoices, documents, dashboard, audit, reports, charge_templates, exchange_rates, credit_limits, tenants, mobile, search, notifications, storage
from .core.middleware import AuditMiddleware, TenantMiddleware, SecurityHeadersMiddleware
from .core.websocket import websocket_endpoint

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(name)s] %(levelname)s: %(message)s",
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Lifespan handler for startup/shutdown (replaces deprecated on_event)."""
    if settings.DEBUG:
        init_db()
        print("[FreightFlow] Database initialized (dev mode)")
    else:
        print("[FreightFlow] Production mode — use Alembic for migrations")
    yield
    # Cleanup on shutdown if needed


app = FastAPI(
    title="FreightFlow ERP",
    description="国际物流货代 ERP 管理系统",
    version="1.0.0",
    lifespan=lifespan,
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.ALLOWED_ORIGINS.split(",") if settings.ALLOWED_ORIGINS else ["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Middleware (order matters: last added = first executed)
app.add_middleware(SecurityHeadersMiddleware)  # Security headers — outermost
app.add_middleware(AuditMiddleware)
app.add_middleware(TenantMiddleware)


# Register routers (v1 API)
app.include_router(auth.router, prefix="/api/v1/auth", tags=["认证"])
app.include_router(customers.router, prefix="/api/v1/customers", tags=["客户管理"])
app.include_router(orders.router, prefix="/api/v1/orders", tags=["订单管理"])
app.include_router(shipments.router, prefix="/api/v1/shipments", tags=["货运跟踪"])
app.include_router(invoices.router, prefix="/api/v1/invoices", tags=["费用结算"])
app.include_router(dashboard.router, prefix="/api/v1/dashboard", tags=["仪表盘"])
app.include_router(documents.router, prefix="/api/v1/documents", tags=["单证管理"])
app.include_router(audit.router, prefix="/api/v1/audit", tags=["审计日志"])
app.include_router(reports.router, prefix="/api/v1/reports", tags=["数据分析"])
app.include_router(charge_templates.router, prefix="/api/v1/charge-templates", tags=["费用模板"])
app.include_router(exchange_rates.router, prefix="/api/v1/exchange-rates", tags=["汇率管理"])
app.include_router(credit_limits.router, prefix="/api/v1/credit-limits", tags=["信用额度"])
app.include_router(tenants.router, prefix="/api/v1/tenants", tags=["租户管理"])
app.include_router(mobile.router, prefix="/api/v1/mobile", tags=["移动端API"])
app.include_router(search.router, prefix="/api/v1/search", tags=["全局搜索"])
app.include_router(notifications.router, prefix="/api/v1/notifications", tags=["通知管理"])
app.include_router(storage.router, prefix="/api/v1/storage", tags=["文件存储"])


# WebSocket endpoint for real-time notifications
@app.websocket("/ws")
async def ws_endpoint(websocket: WebSocket):
    token = websocket.query_params.get("token")
    if not token:
        await websocket.close(code=4001, reason="Missing token")
        return
    await websocket_endpoint(websocket, token)


@app.get("/api/health")
def health_check():
    """Health check endpoint with database connectivity + pool stats."""
    from .core.db_monitor import get_db_health_details, validate_pool_config, install_slow_query_listener

    # Install slow query listener once (idempotent after first call)
    try:
        install_slow_query_listener()
    except Exception:
        pass  # Already installed or not critical

    db_health = get_db_health_details()
    pool_warnings = validate_pool_config()

    status = db_health["status"]
    if pool_warnings:
        status = "degraded" if status == "healthy" else status

    return {
        "status": status,
        "service": "FreightFlow ERP",
        "database": db_health["database"],
        "db_latency_ms": db_health.get("latency_ms"),
        "pool": db_health.get("pool", {}),
        "warnings": pool_warnings,
    }


@app.get("/")
def root():
    return {
        "name": "FreightFlow ERP",
        "version": "1.0.0",
        "docs": "/docs",
        "api_base": "/api/v1",
        "modules": [
            {"name": "认证", "path": "/api/v1/auth"},
            {"name": "客户管理", "path": "/api/v1/customers"},
            {"name": "订单管理", "path": "/api/v1/orders"},
            {"name": "货运跟踪", "path": "/api/v1/shipments"},
            {"name": "费用结算", "path": "/api/v1/invoices"},
            {"name": "仪表盘", "path": "/api/v1/dashboard"},
            {"name": "单证管理", "path": "/api/v1/documents"},
            {"name": "审计日志", "path": "/api/v1/audit"},
            {"name": "数据分析", "path": "/api/v1/reports"},
            {"name": "费用模板", "path": "/api/v1/charge-templates"},
            {"name": "汇率管理", "path": "/api/v1/exchange-rates"},
            {"name": "信用额度", "path": "/api/v1/credit-limits"},
            {"name": "移动端API", "path": "/api/v1/mobile"},
            {"name": "全局搜索", "path": "/api/v1/search"},
            {"name": "文件存储", "path": "/api/v1/storage"},
        ],
    }
