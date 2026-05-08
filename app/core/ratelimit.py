"""简单内存速率限制器 — 基于 IP + 路径。

生产环境建议替换为 Redis-backed 限流（如 slowapi + redis）。
"""
import time
import threading
from collections import defaultdict
from functools import wraps
from fastapi import Request, HTTPException
from starlette.status import HTTP_429_TOO_MANY_REQUESTS


class RateLimiter:
    """滑动窗口速率限制器。

    Args:
        max_requests: 时间窗口内最大请求数
        window_seconds: 时间窗口（秒）
    """

    def __init__(self, max_requests: int = 10, window_seconds: int = 60):
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        # key -> list of timestamps
        self._requests: dict[str, list[float]] = defaultdict(list)
        self._lock = threading.Lock()

    def _is_allowed(self, key: str) -> bool:
        now = time.time()
        cutoff = now - self.window_seconds
        with self._lock:
            timestamps = self._requests[key]
            # Remove expired entries
            self._requests[key] = [t for t in timestamps if t > cutoff]
            if len(self._requests[key]) >= self.max_requests:
                return False
            self._requests[key].append(now)
            return True

    def is_allowed(self, key: str) -> bool:
        return self._is_allowed(key)

    def cleanup(self):
        """清理过期条目（定期调用）。"""
        now = time.time()
        cutoff = now - self.window_seconds
        with self._lock:
            keys_to_remove = [
                k for k, v in self._requests.items()
                if not v or max(v) < cutoff
            ]
            for k in keys_to_remove:
                del self._requests[k]


# Global instances
login_limiter = RateLimiter(max_requests=5, window_seconds=300)  # 5次/5分钟
register_limiter = RateLimiter(max_requests=3, window_seconds=3600)  # 3次/1小时
general_limiter = RateLimiter(max_requests=60, window_seconds=60)  # 60次/分钟


def get_client_ip(request: Request) -> str:
    """获取客户端真实 IP。"""
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return (request.client and request.client.host) or "unknown"


def check_rate_limit(request: Request, limiter: RateLimiter | None = None):
    """在路由依赖中调用，检查速率限制。

    Args:
        request: FastAPI Request
        limiter: 自定义限流器，默认用 general_limiter
    """
    if limiter is None:
        limiter = general_limiter
    ip = get_client_ip(request)
    path = request.url.path
    key = f"{ip}:{path}"
    if not limiter.is_allowed(key):
        raise HTTPException(
            status_code=HTTP_429_TOO_MANY_REQUESTS,
            detail="请求过于频繁，请稍后再试",
        )
