from typing import Literal

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status

from app.api.deps import get_current_user, rate_limit_action
from app.core.config import get_settings
from app.models.user import User
from app.services.storage import (
    StorageNotConfiguredError,
    StorageUploadError,
    create_signed_url,
    upload_image_to_supabase,
)

router = APIRouter(prefix="/media", tags=["Media Storage"])


@router.post("/upload")
async def upload_media(
    file: UploadFile = File(...),
    visibility: Literal["public", "private"] = Query(default="public"),
    current_user: User = Depends(get_current_user),
    _: None = Depends(rate_limit_action("media_upload", limit=20, window_seconds=60)),
):
    content = await file.read()
    try:
        return upload_image_to_supabase(
            content=content,
            content_type=file.content_type or "",
            user_id=current_user.id,
            visibility=visibility,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc
    except StorageNotConfiguredError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc
    except StorageUploadError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc


@router.get("/signed-url")
def get_private_signed_url(
    path: str = Query(..., min_length=3),
    current_user: User = Depends(get_current_user),
):
    settings = get_settings()
    # Enforce user isolation: users can only sign objects under their own prefix
    if not path.startswith(f"{current_user.id}/") and current_user.role not in {"admin", "moderator"}:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied to this media object.")
    try:
        url = create_signed_url(bucket=settings.supabase_private_bucket, object_path=path)
        return {"url": url}
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc
    except StorageNotConfiguredError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc
    except StorageUploadError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc
