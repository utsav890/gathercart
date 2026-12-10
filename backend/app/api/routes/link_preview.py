from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import get_optional_user, rate_limit_action
from app.core.config import get_settings
from app.core.database import get_db
from app.models.user import User
from app.schemas.product import LinkPreviewRequest
from app.services.link_intelligence.link_preview_service import generate_link_preview
from app.services.link_intelligence.url_validator import UnsafeUrlError

router = APIRouter(tags=["Link Intelligence"])
settings = get_settings()


@router.post("/link-preview")
def preview_product_link(
    payload: LinkPreviewRequest,
    viewer: Optional[User] = Depends(get_optional_user),
    db: Session = Depends(get_db),
    _: None = Depends(rate_limit_action("link_preview", limit=20, window_seconds=60)),
):
    resolve_dns = settings.environment not in {"test"}
    try:
        return generate_link_preview(
            db,
            raw_url=payload.url,
            viewer_id=viewer.id if viewer else None,
            resolve_dns=resolve_dns,
            allow_network_fetch=True,
        )
    except UnsafeUrlError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc
