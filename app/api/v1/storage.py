"""文件存储 API — 上传/下载/删除/预签名 URL。"""
import io
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Query
from sqlalchemy.orm import Session

from ...database import get_db
from ...core.storage import get_storage, reset_storage
from ...models.user import User
from .auth import _get_current_user

router = APIRouter()


@router.post("/upload")
def upload_file(
    file: UploadFile = File(...),
    current_user: User = Depends(_get_current_user),
    db: Session = Depends(get_db),
):
    """上传文件到存储后端（本地或 MinIO）。"""
    if not file.filename:
        raise HTTPException(status_code=400, detail="文件名不能为空")

    contents = file.file.read()
    data = contents if isinstance(contents, bytes) else contents.encode("utf-8")

    storage = get_storage()
    key = storage.upload(
        file_data=data,
        filename=file.filename,
        content_type=file.content_type or "application/octet-stream",
    )

    url = storage.get_url(key)
    file_size = storage.get_file_size(key)

    return {
        "key": key,
        "filename": file.filename,
        "content_type": file.content_type,
        "file_size": file_size,
        "url": url,
        "storage_backend": type(storage).__name__,
    }


@router.get("/download/{key}")
def download_file(
    key: str,
    current_user: User = Depends(_get_current_user),
):
    """获取文件下载 URL（MinIO 返回预签名 URL，本地返回相对路径）。"""
    storage = get_storage()
    url = storage.get_url(key)
    if not url:
        raise HTTPException(status_code=404, detail="文件不存在")

    file_size = storage.get_file_size(key)
    return {
        "key": key,
        "url": url,
        "file_size": file_size,
        "storage_backend": type(storage).__name__,
    }


@router.delete("/{key}")
def delete_file(
    key: str,
    current_user: User = Depends(_get_current_user),
):
    """删除存储中的文件。"""
    storage = get_storage()
    if not storage.exists(key):
        raise HTTPException(status_code=404, detail="文件不存在")

    success = storage.delete(key)
    if not success:
        raise HTTPException(status_code=500, detail="删除失败")

    return {"key": key, "deleted": True}


@router.get("/presigned-upload")
def get_presigned_upload_url(
    filename: str = Query(..., description="要上传的文件名"),
    content_type: Optional[str] = Query(None, description="MIME 类型"),
    current_user: User = Depends(_get_current_user),
):
    """获取预签名上传 URL（仅 MinIO 后端支持，用于浏览器直传）。"""
    storage = get_storage()
    url = storage.get_presigned_upload_url(
        filename=filename,
        content_type=content_type or "application/octet-stream",
    )

    if not url:
        raise HTTPException(
            status_code=501,
            detail="当前存储后端不支持预签名上传（仅 MinIO/S3 支持）",
        )

    return {
        "upload_url": url,
        "filename": filename,
        "message": "请使用 PUT 方法将文件上传到 upload_url，上传后使用返回的 key 关联到业务记录",
    }


@router.get("/info")
def storage_info(
    current_user: User = Depends(_get_current_user),
):
    """获取当前存储后端信息。"""
    storage = get_storage()
    return {
        "backend": type(storage).__name__,
        "config": {
            "storage_backend_env": __import__("os").environ.get("STORAGE_BACKEND", "local"),
            "upload_dir": str(getattr(storage, "base_dir", "N/A")),
        },
    }
