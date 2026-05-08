"""速率限制器单元测试。"""
import time
import pytest

from app.core.ratelimit import RateLimiter


class TestRateLimiter:
    def test_allows_within_limit(self):
        """请求数在限制内时放行。"""
        limiter = RateLimiter(max_requests=3, window_seconds=60)
        assert limiter.is_allowed("test-key") is True
        assert limiter.is_allowed("test-key") is True
        assert limiter.is_allowed("test-key") is True

    def test_blocks_over_limit(self):
        """超过限制时拒绝。"""
        limiter = RateLimiter(max_requests=2, window_seconds=60)
        assert limiter.is_allowed("test-key") is True
        assert limiter.is_allowed("test-key") is True
        assert limiter.is_allowed("test-key") is False

    def test_different_keys_independent(self):
        """不同 key 独立计数。"""
        limiter = RateLimiter(max_requests=1, window_seconds=60)
        assert limiter.is_allowed("key-a") is True
        assert limiter.is_allowed("key-a") is False
        assert limiter.is_allowed("key-b") is True  # Independent

    def test_window_expiry(self):
        """窗口过期后重新允许。"""
        limiter = RateLimiter(max_requests=1, window_seconds=1)
        assert limiter.is_allowed("test-key") is True
        assert limiter.is_allowed("test-key") is False
        time.sleep(1.1)  # Wait for window to expire
        assert limiter.is_allowed("test-key") is True

    def test_cleanup_removes_expired(self):
        """清理过期条目。"""
        limiter = RateLimiter(max_requests=5, window_seconds=1)
        limiter.is_allowed("keep-me")
        limiter.is_allowed("expire-me")
        time.sleep(1.1)
        limiter.cleanup()

        # After cleanup, the key should be removed (all timestamps expired)
        assert "expire-me" not in limiter._requests

    def test_cleanup_keeps_active(self):
        """清理时保留活跃条目。"""
        limiter = RateLimiter(max_requests=5, window_seconds=60)
        limiter.is_allowed("active-key")
        limiter.cleanup()
        assert "active-key" in limiter._requests

    def test_sliding_window_behavior(self):
        """滑动窗口行为：中间请求过期后腾出空间。"""
        limiter = RateLimiter(max_requests=2, window_seconds=1)
        assert limiter.is_allowed("test") is True  # t=0
        time.sleep(0.6)
        assert limiter.is_allowed("test") is True  # t=0.6 (still within window of first)
        time.sleep(0.5)  # t=1.1 — first request expired
        assert limiter.is_allowed("test") is True  # Should be allowed again

    def test_thread_safety(self):
        """多线程并发访问不崩溃。"""
        import threading
        limiter = RateLimiter(max_requests=100, window_seconds=60)
        errors = []

        def make_requests():
            try:
                for _ in range(20):
                    limiter.is_allowed("shared-key")
            except Exception as e:
                errors.append(e)

        threads = [threading.Thread(target=make_requests) for _ in range(10)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        assert len(errors) == 0, f"Thread safety errors: {errors}"
