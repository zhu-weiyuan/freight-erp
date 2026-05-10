"""数据库连接池监控与慢查询日志。"""
import logging
import os
import time
from typing import Optional

from sqlalchemy import event, text
from sqlalchemy.engine import Engine

from ..database import engine
from ..config import settings

logger = logging.getLogger("freightflow.db_monitor")

# Slow query threshold in seconds (configurable via env)
SLOW_QUERY_THRESHOLD: float = float(os.getenv("DB_SLOW_QUERY_THRESHOLD", "0.5"))


def _get_pool_stats() -> dict:
    """获取连接池统计信息。"""
    pool = engine.pool
    stats: dict = {}

    if hasattr(pool, "status"):
        stats["status"] = pool.status
    else:
        # Fallback for SQLite (StaticPool / NullPool)
        stats["status"] = "sqlite"

    # Try to get pool size info (available on QueuePool, not StaticPool)
    try:
        if hasattr(pool, "size"):
            stats["pool_size"] = pool.size()
    except Exception:
        pass

    try:
        if hasattr(pool, "checkedin"):
            stats["idle_connections"] = pool.checkedin()
    except Exception:
        pass

    try:
        if hasattr(pool, "checkedout"):
            stats["active_connections"] = pool.checkedout()
    except Exception:
        pass

    try:
        if hasattr(pool, "overflow"):
            stats["overflow_connections"] = pool.overflow()
    except Exception:
        pass

    try:
        if hasattr(pool, "total_overflow"):
            stats["peak_overflow"] = pool.total_overflow()
    except Exception:
        pass

    try:
        if hasattr(pool, "checkedout"):
            stats["pool_usage_ratio"] = round(
                pool.checkedout() / max(pool.size(), 1), 2
            )
    except Exception:
        pass

    return stats


def get_db_health_details() -> dict:
    """获取详细的数据库健康信息，包括连接池状态。"""
    db_ok = False
    latency_ms = None
    error_msg = None

    try:
        from ..database import SessionLocal
        db = SessionLocal()
        start = time.perf_counter()
        db.execute(text("SELECT 1"))
        elapsed = (time.perf_counter() - start) * 1000
        latency_ms = round(elapsed, 2)
        db.close()
        db_ok = True
    except Exception as e:
        error_msg = str(e)

    pool_stats = _get_pool_stats()

    # Determine status
    if not db_ok:
        status = "unhealthy"
    elif latency_ms and latency_ms > 1000:
        status = "degraded"
    else:
        status = "healthy"

    return {
        "status": status,
        "database": db_ok,
        "latency_ms": latency_ms,
        "pool": pool_stats,
        "error": error_msg,
    }


def validate_pool_config() -> list[str]:
    """验证连接池配置是否合理，返回警告列表。"""
    warnings: list[str] = []

    pool_size = int(os.getenv("DB_POOL_SIZE", "20"))
    max_overflow = int(os.getenv("DB_MAX_OVERFLOW", "40"))
    pool_recycle = 3600
    connect_timeout = int(os.getenv("DB_CONNECT_TIMEOUT", "10"))

    if pool_size < 5:
        warnings.append(
            f"DB_POOL_SIZE={pool_size} 过低，建议至少 5（并发场景建议 20+）"
        )
    if max_overflow < pool_size:
        warnings.append(
            f"DB_MAX_OVERFLOW={max_overflow} 小于 DB_POOL_SIZE={pool_size}，"
            "建议 max_overflow >= pool_size 以应对突发流量"
        )
    if connect_timeout < 5:
        warnings.append(
            f"DB_CONNECT_TIMEOUT={connect_timeout}s 过短，可能导致连接超时"
        )

    # Warn about SQLite in production
    if "sqlite" in settings.DATABASE_URL and settings.is_production:
        warnings.append(
            "生产环境使用 SQLite，建议切换到 PostgreSQL 以获得更好的并发性能"
        )

    return warnings


def install_slow_query_listener():
    """安装慢查询监听器，自动记录超过阈值的 SQL。"""

    @event.listens_for(Engine, "before_cursor_execute")
    def before_cursor_execute(conn, cursor, statement, parameters, context, executemany):
        conn.info.setdefault("query_start_times", {})[id(cursor)] = time.perf_counter()

    @event.listens_for(Engine, "after_cursor_execute")
    def after_cursor_execute(conn, cursor, statement, parameters, context, executemany):
        start = conn.info.get("query_start_times", {}).pop(id(cursor), None)
        if start is not None:
            elapsed = time.perf_counter() - start
            if elapsed >= SLOW_QUERY_THRESHOLD:
                logger.warning(
                    "SLOW QUERY (%.3fs): %s [params=%s]",
                    elapsed,
                    statement[:200],
                    str(parameters)[:100],
                )

    @event.listens_for(Engine, "handle_error")
    def handle_error(err_context):
        start = err_context.connection.info.get("query_start_times", {}).pop(
            id(err_context.cursor), None
        )
        if start is not None:
            elapsed = time.perf_counter() - start
            logger.error(
                "FAILED QUERY (%.3fs): %s [error=%s]",
                elapsed,
                err_context.statement[:200],
                str(err_context.original_exception)[:100],
            )
