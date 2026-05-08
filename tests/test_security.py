"""安全加固测试 — 速率限制 + 密码强度 + 安全头。"""
import pytest
from httpx import AsyncClient, ASGITransport

from app.main import app


@pytest.fixture
def client():
    """Test client for FastAPI."""
    transport = ASGITransport(app=app)
    return AsyncClient(transport=transport, base_url="http://test")


# ─── 速率限制测试 ─────────────────────────────────────

class TestRateLimiting:
    async def test_login_rate_limit(self, client):
        """登录接口应该有限速 — 5次/5分钟。"""
        results = []
        for _ in range(7):
            resp = await client.post("/api/v1/auth/login", json={
                "username": "admin",
                "password": "wrongpassword",
            })
            results.append(resp.status_code)

        assert 429 in results, f"Expected rate limit (429), got: {results}"

    async def test_login_after_limit_shows_429(self, client):
        """触发限流后应返回 429 状态码。"""
        for _ in range(5):
            await client.post("/api/v1/auth/login", json={
                "username": "admin",
                "password": "wrongpassword",
            })
        resp = await client.post("/api/v1/auth/login", json={
            "username": "admin",
            "password": "wrongpassword",
        })
        assert resp.status_code == 429


# ─── 密码强度测试 ─────────────────────────────────────

class TestPasswordStrength:
    def test_weak_password_rejected(self):
        """弱密码应该被拒绝。"""
        from app.utils.validators import validate_password_strength
        ok, msg = validate_password_strength("123456")
        assert not ok
        assert "长度" in msg or "至少" in msg

    def test_short_password_rejected(self):
        """过短密码应该被拒绝。"""
        from app.utils.validators import validate_password_strength
        ok, msg = validate_password_strength("Ab1!")
        assert not ok

    def test_missing_char_types_rejected(self):
        """缺少字符类型的密码应该被拒绝。"""
        from app.utils.validators import validate_password_strength
        # Only lowercase + digits (missing uppercase and special)
        ok, msg = validate_password_strength("abcdefg1")
        assert not ok

    def test_common_pattern_rejected(self):
        """常见弱密码模式应该被拒绝。"""
        from app.utils.validators import validate_password_strength
        ok, msg = validate_password_strength("Password1!")
        assert not ok
        assert "弱密码" in msg or "常见" in msg

    def test_strong_password_accepted(self):
        """强密码应该通过。"""
        from app.utils.validators import validate_password_strength
        ok, msg = validate_password_strength("MyS3cure#Pass!")
        assert ok
        assert msg == ""

    def test_password_cannot_contain_username(self):
        """密码不能包含用户名。"""
        from app.utils.validators import validate_password_with_username
        # Use a username that's NOT in the weak password blacklist
        ok, msg = validate_password_with_username(
            "Zhangsan99!", username="zhangsan", email=""
        )
        assert not ok
        assert "用户名" in msg

    def test_password_cannot_contain_email_prefix(self):
        """密码不能包含邮箱前缀。"""
        from app.utils.validators import validate_password_with_username
        ok, msg = validate_password_with_username(
            "zhangsan99!", username="zs", email="zhangsan@example.com"
        )
        assert not ok
        assert "邮箱" in msg

    def test_valid_password_with_context(self):
        """通过所有检查的密码应该被接受。"""
        from app.utils.validators import validate_password_with_username
        ok, msg = validate_password_with_username(
            "Tr0ub4dor&3", username="admin", email="admin@example.com"
        )
        assert ok


# ─── 安全响应头测试 ─────────────────────────────────────

class TestSecurityHeaders:
    async def test_x_content_type_options(self, client):
        """应该包含 X-Content-Type-Options: nosniff。"""
        resp = await client.get("/")
        assert resp.headers.get("x-content-type-options") == "nosniff"

    async def test_x_frame_options(self, client):
        """应该包含 X-Frame-Options: DENY。"""
        resp = await client.get("/")
        assert resp.headers.get("x-frame-options") == "DENY"

    async def test_x_xss_protection(self, client):
        """应该包含 X-XSS-Protection。"""
        resp = await client.get("/")
        assert "1" in (resp.headers.get("x-xss-protection") or "")

    async def test_server_header_removed(self, client):
        """不应该暴露 server 头信息。"""
        resp = await client.get("/")
        server_val = resp.headers.get("server", "").lower()
        assert "uvicorn" not in server_val

    async def test_cors_allows_localhost(self, client):
        """CORS 应该允许 localhost:3000。"""
        resp = await client.options(
            "/",
            headers={
                "origin": "http://localhost:3000",
                "access-control-request-method": "GET",
            },
        )
        assert resp.status_code in (200, 204)


# ─── 认证安全测试 ─────────────────────────────────────

class TestAuthSecurity:
    async def test_missing_token_returns_401(self, client):
        """无 token 访问受保护接口应返回 401。"""
        resp = await client.get("/api/v1/auth/me")
        assert resp.status_code == 401

    async def test_invalid_token_returns_401(self, client):
        """无效 token 应返回 401。"""
        resp = await client.get(
            "/api/v1/auth/me",
            headers={"Authorization": "Bearer invalid.token.here"},
        )
        assert resp.status_code == 401

    async def test_inactive_user_returns_401(self, client):
        """禁用用户应返回 401。"""
        login_resp = await client.post("/api/v1/auth/login", json={
            "username": "admin",
            "password": "admin123",
        })
        if login_resp.status_code != 200:
            pytest.skip("Login failed — seed data may not be loaded")

        token = login_resp.json()["access_token"]

        from app.database import SessionLocal
        from app.models.user import User
        db = SessionLocal()
        try:
            user = db.query(User).filter(User.username == "admin").first()
            if user:
                user.is_active = False
                db.commit()

                resp = await client.get(
                    "/api/v1/auth/me",
                    headers={"Authorization": f"Bearer {token}"},
                )
                assert resp.status_code == 401

            if user:
                user.is_active = True
                db.commit()
        finally:
            db.close()
