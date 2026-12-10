import os
import uuid
from typing import Literal

import httpx

from app.core.config import get_settings

ALLOWED_IMAGE_TYPES = {
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
    "image/gif": ".gif",
}


class StorageNotConfiguredError(RuntimeError):
    """Raised when Supabase Storage credentials are not set."""


class StorageUploadError(RuntimeError):
    """Raised when Supabase Storage returns an error."""


def _require_supabase_config():
    settings = get_settings()
    if not settings.supabase_url or not settings.supabase_service_role_key:
        raise StorageNotConfiguredError(
            "Supabase Storage is not configured. Set SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY."
        )
    return settings


def upload_image_to_supabase(
    *,
    content: bytes,
    content_type: str,
    user_id: str,
    visibility: Literal["public", "private"] = "public",
) -> dict:
    """Upload a validated image directly to Supabase Storage (never local disk)."""
    settings = _require_supabase_config()

    if content_type not in ALLOWED_IMAGE_TYPES:
        raise ValueError("Unsupported image format. Allowed: JPEG, PNG, WebP, GIF.")
    if len(content) == 0:
        raise ValueError("Uploaded file is empty.")
    if len(content) > settings.max_upload_bytes:
        raise ValueError("Image exceeds maximum allowed size of 5 MB.")

    bucket = (
        settings.supabase_storage_bucket
        if visibility == "public"
        else settings.supabase_private_bucket
    )
    ext = ALLOWED_IMAGE_TYPES[content_type]
    object_path = f"{user_id}/{uuid.uuid4().hex}{ext}"
    base_url = settings.supabase_url.rstrip("/")

    headers = {
        "Authorization": f"Bearer {settings.supabase_service_role_key}",
        "apikey": settings.supabase_service_role_key,
        "Content-Type": content_type,
        "x-upsert": "false",
    }

    upload_url = f"{base_url}/storage/v1/object/{bucket}/{object_path}"
    with httpx.Client(timeout=20.0) as client:
        resp = client.post(upload_url, content=content, headers=headers)
        if resp.status_code not in (200, 201):
            raise StorageUploadError(f"Storage upload failed ({resp.status_code}).")

        if visibility == "public":
            public_url = f"{base_url}/storage/v1/object/public/{bucket}/{object_path}"
            return {"bucket": bucket, "path": object_path, "url": public_url, "is_private": False}

        signed_url = create_signed_url(bucket=bucket, object_path=object_path, expires_in=3600)
        return {"bucket": bucket, "path": object_path, "url": signed_url, "is_private": True}


def create_signed_url(*, bucket: str, object_path: str, expires_in: int = 3600) -> str:
    """Generate a time-limited signed URL for a private Supabase Storage object."""
    settings = _require_supabase_config()
    base_url = settings.supabase_url.rstrip("/")
    clean_path = object_path.lstrip("/")
    # Ensure no path traversal
    if ".." in clean_path or os.path.isabs(clean_path):
        raise ValueError("Invalid object path.")

    headers = {
        "Authorization": f"Bearer {settings.supabase_service_role_key}",
        "apikey": settings.supabase_service_role_key,
        "Content-Type": "application/json",
    }
    sign_endpoint = f"{base_url}/storage/v1/object/sign/{bucket}/{clean_path}"
    with httpx.Client(timeout=15.0) as client:
        resp = client.post(sign_endpoint, json={"expiresIn": expires_in}, headers=headers)
        if resp.status_code != 200:
            raise StorageUploadError("Could not generate signed URL.")
        signed_path = resp.json().get("signedURL") or resp.json().get("signedUrl")
        if not signed_path:
            raise StorageUploadError("Missing signedURL in storage response.")
        if signed_path.startswith("http"):
            return signed_path
        return f"{base_url}/storage/v1{signed_path}" if signed_path.startswith("/object") else f"{base_url}{signed_path}"
