from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import get_optional_user, rate_limit_action
from app.core.database import get_db
from app.models.user import User
from app.services.ai.search_orchestrator import (
    execute_ai_search,
    follow_up_search,
    get_search_results,
    get_search_status,
)

router = APIRouter(prefix="/search", tags=["AI Smart Product Search"])


class AISearchRequest(BaseModel):
    query: str = Field(min_length=1, max_length=1024)
    location: Optional[str] = Field(default=None, max_length=80)


class URLSearchRequest(BaseModel):
    url: str = Field(min_length=4, max_length=1024)
    location: Optional[str] = Field(default=None, max_length=80)


class FollowUpRequest(BaseModel):
    message: str = Field(min_length=1, max_length=1000)


@router.post("/ai")
def run_ai_search(
    payload: AISearchRequest,
    viewer: Optional[User] = Depends(get_optional_user),
    db: Session = Depends(get_db),
    _: None = Depends(rate_limit_action("ai_search", limit=30, window_seconds=60)),
):
    return execute_ai_search(
        db,
        query=payload.query,
        location=payload.location,
        user_id=viewer.id if viewer else None,
        force_url=False,
    )


@router.post("/url")
def run_url_search(
    payload: URLSearchRequest,
    viewer: Optional[User] = Depends(get_optional_user),
    db: Session = Depends(get_db),
    _: None = Depends(rate_limit_action("url_search", limit=30, window_seconds=60)),
):
    return execute_ai_search(
        db,
        query=payload.url,
        location=payload.location,
        user_id=viewer.id if viewer else None,
        force_url=True,
    )


@router.get("/{search_id}/status")
def read_search_status(search_id: str, db: Session = Depends(get_db)):
    data = get_search_status(db, search_id)
    if not data:
        raise HTTPException(status_code=404, detail="Search session not found")
    return data


@router.get("/{search_id}/results")
def read_search_results(search_id: str, db: Session = Depends(get_db)):
    data = get_search_results(db, search_id)
    if not data:
        raise HTTPException(status_code=404, detail="Search session not found")
    return data


@router.post("/{search_id}/follow-up")
def run_search_follow_up(
    search_id: str,
    payload: FollowUpRequest,
    db: Session = Depends(get_db),
    _: None = Depends(rate_limit_action("search_followup", limit=30, window_seconds=60)),
):
    data = follow_up_search(db, search_id=search_id, message=payload.message)
    if not data:
        raise HTTPException(status_code=404, detail="Search session not found")
    return data
