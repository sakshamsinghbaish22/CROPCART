import uuid
from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from fastapi import HTTPException, UploadFile, status

from app.core.config import get_settings

settings = get_settings()

ALLOWED_IMAGE_TYPES = {
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
}

ALLOWED_DOC_TYPES = {
    **ALLOWED_IMAGE_TYPES,
    "application/pdf": ".pdf",
}

MAX_IMAGE_BYTES = 5 * 1024 * 1024  # 5 MB
MAX_DOC_BYTES = 10 * 1024 * 1024  # 10 MB


def _matches_magic_bytes(data: bytes, mime_type: str) -> bool:
    if len(data) < 12:
        return False
    if mime_type == "image/jpeg":
        return data[:3] == b"\xff\xd8\xff"
    if mime_type == "image/png":
        return data[:8] == b"\x89PNG\r\n\x1a\n"
    if mime_type == "image/webp":
        return data[:4] == b"RIFF" and data[8:12] == b"WEBP"
    if mime_type == "application/pdf":
        return data[:5] == b"%PDF-"
    return False


@dataclass
class StoredFile:
    storage_key: str
    public_url: Optional[str]
    mime_type: str
    file_size: int
    original_filename: str


class StorageBackend(ABC):
    @abstractmethod
    def save_bytes(self, key: str, data: bytes) -> None: ...

    @abstractmethod
    def read_bytes(self, key: str) -> bytes: ...

    @abstractmethod
    def exists(self, key: str) -> bool: ...

    @abstractmethod
    def delete(self, key: str) -> None: ...


class LocalStorageBackend(StorageBackend):
    def __init__(self, base_dir: str) -> None:
        self.base_path = Path(base_dir).resolve()
        self.base_path.mkdir(parents=True, exist_ok=True)

    def _safe_path(self, key: str) -> Path:
        clean_key = key.lstrip("/").replace("..", "")
        target = (self.base_path / clean_key).resolve()
        if not str(target).startswith(str(self.base_path)):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid storage path.")
        return target

    def save_bytes(self, key: str, data: bytes) -> None:
        target = self._safe_path(key)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)

    def read_bytes(self, key: str) -> bytes:
        target = self._safe_path(key)
        if not target.exists():
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Stored file not found.")
        return target.read_bytes()

    def exists(self, key: str) -> bool:
        return self._safe_path(key).exists()

    def delete(self, key: str) -> None:
        target = self._safe_path(key)
        if target.exists():
            target.unlink()


class S3StorageBackend(StorageBackend):
    """Production S3-compatible storage adapter interface (requires boto3 + S3 credentials)."""

    def __init__(self) -> None:
        if not settings.S3_BUCKET_NAME:
            raise RuntimeError("S3_BUCKET_NAME must be configured when STORAGE_BACKEND=s3.")

    def save_bytes(self, key: str, data: bytes) -> None:
        raise NotImplementedError("Configure boto3 client to enable S3 uploads in production.")

    def read_bytes(self, key: str) -> bytes:
        raise NotImplementedError("Configure boto3 client to enable S3 downloads in production.")

    def exists(self, key: str) -> bool:
        return False

    def delete(self, key: str) -> None:
        raise NotImplementedError("Configure boto3 client to enable S3 deletes in production.")


def get_storage_backend() -> StorageBackend:
    if settings.STORAGE_BACKEND == "s3" and settings.S3_BUCKET_NAME:
        return S3StorageBackend()
    return LocalStorageBackend(settings.LOCAL_STORAGE_DIR)


async def save_validated_upload(
    file: UploadFile,
    *,
    scope: str,  # "public" | "private"
    folder: str,
    allow_pdf: bool = False,
) -> StoredFile:
    allowed = ALLOWED_DOC_TYPES if allow_pdf else ALLOWED_IMAGE_TYPES
    max_bytes = MAX_DOC_BYTES if allow_pdf else MAX_IMAGE_BYTES

    mime = (file.content_type or "").lower()
    if mime not in allowed:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported file type '{mime}'. Allowed: {', '.join(allowed.keys())}.",
        )

    data = await file.read()
    if len(data) == 0:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Uploaded file is empty.")
    if len(data) > max_bytes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"File exceeds maximum allowed size of {max_bytes // (1024 * 1024)} MB.",
        )

    if not _matches_magic_bytes(data, mime):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="File content does not match declared file format.",
        )

    ext = allowed[mime]
    safe_name = f"{uuid.uuid4().hex}{ext}"
    storage_key = f"{scope}/{folder}/{safe_name}"

    backend = get_storage_backend()
    backend.save_bytes(storage_key, data)

    public_url = f"/api/v1/storage/public/{folder}/{safe_name}" if scope == "public" else None
    return StoredFile(
        storage_key=storage_key,
        public_url=public_url,
        mime_type=mime,
        file_size=len(data),
        original_filename=(file.filename or f"upload{ext}")[:250],
    )
