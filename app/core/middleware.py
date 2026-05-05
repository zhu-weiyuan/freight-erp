"""中间件：审计日志 + 请求追踪。"""
import time
import logging
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request

logger = logging.getLogger("freightflow.audit")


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
