"""对象存储抽象层 — 支持本地文件系统与 MinIO/S3 兼容存储。

设计目标：
1. 统一接口，底层可切换（本地 ↔ MinIO/S3）
2. 支持预签名 URL 生成（浏览器直传/直下）
3. 自动 fallback：MinIO 不可用时退回本地存储
"""
import io
import os
import uuid
from abc import ABC, abstractmethod
from datetime import timedelta
from pathlib import Path
from typing import Optional

logger = __import__("logging").getLogger("freightflow.storage")

# ─── 配置 ──────────────────────────────────────────────
UPLOAD_DIR = Path(os.getenv("UPLOAD_DIR", "./uploads"))
STORAGE_BACKEND = os.getenv("STORAGE_BACKEND", "local")  # local | minio

MINIO_ENDPOINT = os.getenv("MINIO_ENDPOINT", "")          # e.g. play.min.io:9000
MINIO_ACCESS_KEY = os.getenv("MINIO_ACCESS_KEY", "")
MINIO_SECRET_KEY = os.getenv("MINIO_SECRET_KEY", "")
MINIO_BUCKET = os.getenv("MINIO_BUCKET", "freightflow")
MINIO_SECURE = os.getenv("MINIO_SECURE", "true").lower() == "true"
MINIO_PRESIGN_TTL_MINUTES = int(os.getenv("MINIO_PRESIGN_TTL_MINUTES", "60"))


# ─── 抽象接口 ──────────────────────────────────────────
class StorageBackend(ABC):
    """存储后端抽象基类。"""

    @abstractmethod
    def upload(self, file_data: bytes | io.BytesIO, filename: str, content_type: str = "application/octet-stream") -> str:
        """上传文件，返回存储路径/key。"""
        ...

    @abstractmethod
    def download(self, key: str) -> Optional[bytes]:
        """下载文件内容。"""
        ...

    @abstractmethod
    def delete(self, key: str) -> bool:
        """删除文件。"""
        ...

    @abstractmethod
    def exists(self, key: str) -> bool:
        """检查文件是否存在。"""
        ...

    @abstractmethod
    def get_url(self, key: str, expires_minutes: int = 60) -> Optional[str]:
        """获取访问 URL（本地返回相对路径，MinIO 返回预签名 URL）。"""
        ...

    @abstractmethod
    def get_presigned_upload_url(self, filename: str, content_type: str = "application/octet-stream") -> Optional[str]:
        """获取预签名上传 URL（用于浏览器直传）。"""
        ...

    @abstractmethod
    def get_file_size(self, key: str) -> Optional[int]:
        """获取文件大小（字节）。"""
        ...


# ─── 本地文件系统后端 ──────────────────────────────────
class LocalStorage(StorageBackend):
    """本地文件系统存储。"""

    def __init__(self, base_dir: Path = UPLOAD_DIR):
        self.base_dir = base_dir
        self.base_dir.mkdir(parents=True, exist_ok=True)

    def _safe_key(self, key: str) -> Path:
        """防止路径穿越攻击。"""
        resolved = (self.base_dir / key).resolve()
        if not str(resolved).startswith(str(self.base_dir.resolve())):
            raise ValueError(f"Invalid file path (path traversal attempt): {key}")
        return resolved

    def upload(self, file_data: bytes | io.BytesIO, filename: str, content_type: str = "application/octet-stream") -> str:
        ext = os.path.splitext(filename)[1] or ""
        key = f"{uuid.uuid4().hex}{ext}"
        target = self._safe_key(key)

        if isinstance(file_data, io.BytesIO):
            target.write_bytes(file_data.getvalue())
        else:
            target.write_bytes(file_data)

        logger.info("Local upload: %s → %s (%d bytes)", filename, key, target.stat().st_size)
        return key

    def download(self, key: str) -> Optional[bytes]:
        target = self._safe_key(key)
        if not target.exists():
            return None
        return target.read_bytes()

    def delete(self, key: str) -> bool:
        target = self._safe_key(key)
        if target.exists():
            target.unlink()
            logger.info("Local delete: %s", key)
            return True
        return False

    def exists(self, key: str) -> bool:
        return self._safe_key(key).exists()

    def get_url(self, key: str, expires_minutes: int = 60) -> Optional[str]:
        if not self.exists(key):
            return None
        return f"/uploads/{key}"

    def get_presigned_upload_url(self, filename: str, content_type: str = "application/octet-stream") -> Optional[str]:
        """本地存储不支持预签名上传，返回 None 表示走常规上传。"""
        return None

    def get_file_size(self, key: str) -> Optional[int]:
        target = self._safe_key(key)
        if target.exists():
            return target.stat().st_size
        return None


# ─── MinIO / S3 兼容后端 ──────────────────────────────
class MinioStorage(StorageBackend):
    """MinIO / S3 兼容对象存储。"""

    def __init__(self):
        self.client = None
        self.bucket = MINIO_BUCKET
        self._initialized = False
        if MINIO_ENDPOINT and MINIO_ACCESS_KEY and MINIO_SECRET_KEY:
            try:
                from minio import Minio
                self.client = Minio(
                    MINIO_ENDPOINT,
                    access_key=MINIO_ACCESS_KEY,
                    secret_key=MINIO_SECRET_KEY,
                    secure=MINIO_SECURE,
                )
                # 确保 bucket 存在
                if not self.client.bucket_exists(self.bucket):
                    self.client.make_bucket(self.bucket)
                self._initialized = True
                logger.info("MinIO storage initialized: %s/%s", MINIO_ENDPOINT, self.bucket)
            except Exception as e:
                logger.warning("MinIO init failed, falling back to local: %s", e)
                self._initialized = False

    def _ensure(self):
        if not self._initialized or not self.client:
            raise RuntimeError(
                "MinIO storage not configured. Set MINIO_ENDPOINT, MINIO_ACCESS_KEY, MINIO_SECRET_KEY env vars."
            )

    def upload(self, file_data: bytes | io.BytesIO, filename: str, content_type: str = "application/octet-stream") -> str:
        self._ensure()
        ext = os.path.splitext(filename)[1] or ""
        key = f"{uuid.uuid4().hex}{ext}"

        data_stream: io.BytesIO
        size: int
        if isinstance(file_data, io.BytesIO):
            data_stream = file_data
            size = len(file_data.getvalue())
        else:
            data_stream = io.BytesIO(file_data)
            size = len(file_data)

        self.client.put_object(
            bucket_name=self.bucket,
            object_name=key,
            data=data_stream,
            length=size,
            content_type=content_type,
        )
        logger.info("MinIO upload: %s → %s (%d bytes)", filename, key, size)
        return key

    def download(self, key: str) -> Optional[bytes]:
        self._ensure()
        try:
            response = self.client.get_object(self.bucket, key)
            data = response.read()
            response.close()
            response.release_conn()
            return data
        except Exception as e:
            logger.error("MinIO download failed for %s: %s", key, e)
            return None

    def delete(self, key: str) -> bool:
        self._ensure()
        try:
            self.client.remove_object(self.bucket, key)
            logger.info("MinIO delete: %s", key)
            return True
        except Exception as e:
            logger.error("MinIO delete failed for %s: %s", key, e)
            return False

    def exists(self, key: str) -> bool:
        self._ensure()
        try:
            self.client.stat_object(self.bucket, key)
            return True
        except Exception:
            return False

    def get_url(self, key: str, expires_minutes: int = 60) -> Optional[str]:
        self._ensure()
        if not self.exists(key):
            return None
        try:
            url = self.client.presigned_get_object(
                self.bucket, key, expires=timedelta(minutes=expires_minutes)
            )
            return url
        except Exception as e:
            logger.error("MinIO presign GET failed for %s: %s", key, e)
            return None

    def get_presigned_upload_url(self, filename: str, content_type: str = "application/octet-stream") -> Optional[str]:
        self._ensure()
        ext = os.path.splitext(filename)[1] or ""
        key = f"{uuid.uuid4().hex}{ext}"
        try:
            url = self.client.presigned_put_object(
                self.bucket, key, expires=timedelta(minutes=MINIO_PRESIGN_TTL_MINUTES)
            )
            return url
        except Exception as e:
            logger.error("MinIO presign PUT failed for %s: %s", filename, e)
            return None

    def get_file_size(self, key: str) -> Optional[int]:
        self._ensure()
        try:
            stat = self.client.stat_object(self.bucket, key)
            return stat.size
        except Exception:
            return None


# ─── 工厂函数 ──────────────────────────────────────────
_storage_instance: Optional[StorageBackend] = None


def get_storage() -> StorageBackend:
    """获取全局存储实例（单例，带 fallback）。"""
    global _storage_instance
    if _storage_instance is not None:
        return _storage_instance

    if STORAGE_BACKEND == "minio" and MINIO_ENDPOINT:
        try:
            backend = MinioStorage()
            if backend._initialized:
                _storage_instance = backend
                return _storage_instance
            logger.info("MinIO unavailable, falling back to local storage")
        except Exception as e:
            logger.warning("MinIO init error, falling back to local: %s", e)

    _storage_instance = LocalStorage()
    return _storage_instance


def reset_storage():
    """用于测试：重置存储实例。"""
    global _storage_instance
    _storage_instance = None
