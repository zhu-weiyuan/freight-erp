"""中间件：审计日志 + 请求追踪 + 租户上下文注入。"""
import time
import logging
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

logger = logging.getLogger("freightflow.audit")

# Public paths that don't need tenant context
_PUBLIC_PATHS = {
    "/api/health",
    "/api/v1/auth/login",
    "/api/v1/auth/register",
    "/docs",
    "/openapi.json",
    "/redoc",
}

# Paths that start with these prefixes are public
_PUBLIC_PREFIXES = ("/static",)


class AuditMiddleware(BaseHTTPMiddleware):
    """记录所有 API 请求的审计日志。"""

    async def dispatch(self, request: Request, call_next):
        start_time = time.time()
        
        # Skip static files and health checks
        path = request.url.path
        if path in ("/api/health", "/docs", "/openapi.json", "/redoc") or path.startswith("/static"):
            return await call_next(request)

        user_id = None
        auth_header = request.headers.get("Authorization", "")
        if auth_header.startswith("Bearer "):
            from .security import decode_access_token
            payload = decode_access_token(auth_header[7:])
            if payload:
                user_id = payload.get("sub")

        response = await call_next(request)
        process_time = time.time() - start_time

        logger.info(
            f"{request.method} {path} | status={response.status_code} | "
            f"user={user_id} | time={process_time:.3f}s"
        )
        return response


class TenantMiddleware(BaseHTTPMiddleware):
    """
    从 JWT 中提取 tenant_id 并注入到请求上下文。
    
    放在 AuditMiddleware **之后**（即 app.add_middleware(TenantMiddleware) 在最后调用），
    这样它先于业务逻辑执行。
    """

    async def dispatch(self, request: Request, call_next) -> Response:
        path = request.url.path

        # Skip public paths
        if path in _PUBLIC_PATHS or any(path.startswith(p) for p in _PUBLIC_PREFIXES):
            return await call_next(request)

        # Extract tenant_id from JWT
        auth_header = request.headers.get("Authorization", "")
        if auth_header.startswith("Bearer "):
            from .security import decode_access_token
            payload = decode_access_token(auth_header[7:])
            if payload:
                tenant_id = payload.get("tenant_id")
                role = payload.get("role")
                is_super = (role == "super_admin") if role else False
                if tenant_id:
                    from .tenant import set_current_tenant
                    set_current_tenant(int(tenant_id), is_super)

        response = await call_next(request)

        # Clean up context after response
        from .tenant import clear_current_tenant
        clear_current_tenant()

        return response
