"""文件存储后端 + API 测试。"""
import io
import os
import tempfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.core.storage import (
    LocalStorage,
    MinioStorage,
    get_storage,
    reset_storage,
    StorageBackend,
)


# ─── Fixtures ──────────────────────────────────────────
@pytest.fixture(autouse=True)
def _reset_storage():
    """每个测试后重置存储实例。"""
    yield
    reset_storage()


@pytest.fixture
def local_storage(tmp_path):
    """临时目录中的本地存储实例。"""
    return LocalStorage(base_dir=tmp_path / "uploads")


@pytest.fixture
def auth_headers(admin_jwt):
    """获取管理员认证 header（使用 session-scoped admin token）。"""
    return {"Authorization": f"Bearer {admin_jwt}"}


# ─── LocalStorage 单元测试 ─────────────────────────────
class TestLocalStorage:
    def test_upload_and_download(self, local_storage):
        data = b"hello freightflow"
        key = local_storage.upload(data, "test.txt", "text/plain")
        assert key.endswith(".txt")
        content = local_storage.download(key)
        assert content == data

    def test_upload_bytesio(self, local_storage):
        bio = io.BytesIO(b"bytesio content")
        key = local_storage.upload(bio, "data.bin", "application/octet-stream")
        content = local_storage.download(key)
        assert content == b"bytesio content"

    def test_delete(self, local_storage):
        key = local_storage.upload(b"data", "del.txt")
        assert local_storage.exists(key)
        assert local_storage.delete(key) is True
        assert local_storage.exists(key) is False

    def test_delete_nonexistent(self, local_storage):
        assert local_storage.delete("nonexistent.txt") is False

    def test_get_url(self, local_storage):
        key = local_storage.upload(b"data", "url.txt")
        url = local_storage.get_url(key)
        assert url.startswith("/uploads/")
        assert key in url

    def test_get_url_nonexistent(self, local_storage):
        assert local_storage.get_url("nope.txt") is None

    def test_presigned_upload_not_supported(self, local_storage):
        assert local_storage.get_presigned_upload_url("test.txt") is None

    def test_file_size(self, local_storage):
        data = b"1234567890" * 100
        key = local_storage.upload(data, "size.txt")
        assert local_storage.get_file_size(key) == len(data)

    def test_file_size_nonexistent(self, local_storage):
        assert local_storage.get_file_size("nope.txt") is None

    def test_path_traversal_protection(self, local_storage):
        """防止路径穿越攻击 — _safe_key 直接拦截恶意路径。"""
        with pytest.raises(ValueError, match="path traversal"):
            local_storage._safe_key("../../../etc/passwd")

    def test_unique_keys(self, local_storage):
        key1 = local_storage.upload(b"data1", "same.txt")
        key2 = local_storage.upload(b"data2", "same.txt")
        assert key1 != key2


# ─── MinioStorage 配置测试 ─────────────────────────────
class TestMinioStorageConfig:
    def test_minio_fallback_to_local_when_not_configured(self):
        """未配置 MinIO 环境变量时应 fallback 到本地。"""
        old_backend = os.environ.get("STORAGE_BACKEND")
        os.environ["STORAGE_BACKEND"] = "minio"
        try:
            storage = get_storage()
            # 因为没有 MinIO 凭证，应该 fallback 到 LocalStorage
            assert isinstance(storage, LocalStorage)
        finally:
            if old_backend is None:
                os.environ.pop("STORAGE_BACKEND", None)
            else:
                os.environ["STORAGE_BACKEND"] = old_backend

    def test_minio_class_requires_config(self):
        """MinioStorage 未配置时应 raise。"""
        storage = MinioStorage()
        assert storage._initialized is False
        with pytest.raises(RuntimeError, match="not configured"):
            storage.upload(b"data", "test.txt")


# ─── Storage API 集成测试 ──────────────────────────────
class TestStorageAPI:
    def test_upload_file(self, client, auth_headers):
        files = {"file": ("test.txt", b"upload test content", "text/plain")}
        resp = client.post("/api/v1/storage/upload", files=files, headers=auth_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert data["filename"] == "test.txt"
        assert data["key"] is not None
        assert data["file_size"] == len(b"upload test content")

    def test_upload_no_filename(self, client, auth_headers):
        files = {"file": (None, b"no name", "text/plain")}
        resp = client.post("/api/v1/storage/upload", files=files, headers=auth_headers)
        assert resp.status_code in (400, 422)

    def test_upload_unauthorized(self, client):
        files = {"file": ("test.txt", b"content", "text/plain")}
        resp = client.post("/api/v1/storage/upload", files=files)
        assert resp.status_code == 401

    def test_download_url(self, client, auth_headers):
        # 先上传
        files = {"file": ("download.txt", b"content here", "text/plain")}
        upload_resp = client.post("/api/v1/storage/upload", files=files, headers=auth_headers)
        key = upload_resp.json()["key"]

        # 再获取下载 URL
        resp = client.get(f"/api/v1/storage/download/{key}", headers=auth_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert data["key"] == key
        assert data["url"] is not None

    def test_download_nonexistent(self, client, auth_headers):
        resp = client.get("/api/v1/storage/download/nonexistent-key", headers=auth_headers)
        assert resp.status_code == 404

    def test_delete_file(self, client, auth_headers):
        files = {"file": ("del.txt", b"to delete", "text/plain")}
        upload_resp = client.post("/api/v1/storage/upload", files=files, headers=auth_headers)
        key = upload_resp.json()["key"]

        resp = client.delete(f"/api/v1/storage/{key}", headers=auth_headers)
        assert resp.status_code == 200
        assert resp.json()["deleted"] is True

    def test_delete_nonexistent(self, client, auth_headers):
        resp = client.delete("/api/v1/storage/nonexistent", headers=auth_headers)
        assert resp.status_code == 404

    def test_presigned_upload_local_backend(self, client, auth_headers):
        """本地后端应返回 501。"""
        resp = client.get(
            "/api/v1/storage/presigned-upload",
            params={"filename": "test.txt"},
            headers=auth_headers,
        )
        assert resp.status_code == 501

    def test_storage_info(self, client, auth_headers):
        resp = client.get("/api/v1/storage/info", headers=auth_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert data["backend"] == "LocalStorage"


# ─── DB Monitor 测试 ───────────────────────────────────
class TestDBMonitor:
    def test_get_db_health_details(self):
        from app.core.db_monitor import get_db_health_details
        health = get_db_health_details()
        assert health["status"] in ("healthy", "degraded")
        assert "pool" in health
        assert isinstance(health["database"], bool)

    def test_validate_pool_config_no_warnings(self):
        """合理配置不应产生警告。"""
        from app.core.db_monitor import validate_pool_config
        old_url = os.environ.get("DATABASE_URL")
        os.environ["DATABASE_URL"] = "sqlite:///:memory:"
        try:
            warnings = validate_pool_config()
            # 默认配置下可能有 SQLite 相关警告，但不应有 pool size 警告
            pool_warnings = [w for w in warnings if "POOL_SIZE" in w or "MAX_OVERFLOW" in w]
            assert len(pool_warnings) == 0
        finally:
            if old_url is None:
                os.environ.pop("DATABASE_URL", None)
            else:
                os.environ["DATABASE_URL"] = old_url

    def test_validate_pool_config_low_pool_size(self):
        """pool size 过低应产生警告。"""
        from app.core.db_monitor import validate_pool_config
        old = os.environ.get("DB_POOL_SIZE")
        os.environ["DB_POOL_SIZE"] = "2"
        try:
            warnings = validate_pool_config()
            assert any("POOL_SIZE" in w for w in warnings)
        finally:
            if old is None:
                os.environ.pop("DB_POOL_SIZE", None)
            else:
                os.environ["DB_POOL_SIZE"] = old

    def test_install_slow_query_listener(self):
        """安装慢查询监听器不应报错。"""
        from app.core.db_monitor import install_slow_query_listener
        install_slow_query_listener()  # Should not raise
