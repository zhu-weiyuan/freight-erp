"""FreightFlow ERP — FastAPI 主应用。"""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .database import init_db
from .routes import customers, orders, shipments, invoices, auth

app = FastAPI(
    title="FreightFlow ERP",
    description="国际物流货代 ERP 管理系统",
    version="1.0.0",
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def on_startup():
    """初始化数据库。"""
    init_db()
    print("[FreightFlow] Database initialized")


# Register routers
app.include_router(auth.router, prefix="/api/auth", tags=["认证"])
app.include_router(customers.router, prefix="/api/customers", tags=["客户管理"])
app.include_router(orders.router, prefix="/api/orders", tags=["订单管理"])
app.include_router(shipments.router, prefix="/api/shipments", tags=["货运跟踪"])
app.include_router(invoices.router, prefix="/api/invoices", tags=["费用结算"])


@app.get("/api/health")
def health_check():
    return {"status": "ok", "service": "FreightFlow ERP"}


@app.get("/")
def root():
    return {
        "name": "FreightFlow ERP",
        "version": "1.0.0",
        "docs": "/docs",
        "modules": [
            {"name": "客户管理", "path": "/api/customers"},
            {"name": "订单管理", "path": "/api/orders"},
            {"name": "货运跟踪", "path": "/api/shipments"},
            {"name": "费用结算", "path": "/api/invoices"},
        ],
    }
