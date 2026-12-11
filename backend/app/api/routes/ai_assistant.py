from typing import Dict, List, Optional

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import get_optional_user, rate_limit_action
from app.core.database import get_db
from app.models.user import User
from app.services.ai.nemotron_agent import run_shopping_assistant
from app.services.ai.nemotron_provider import NemotronProvider

router = APIRouter(prefix="/ai", tags=["Nemotron AI Shopping Assistant"])


class ChatTurn(BaseModel):
    role: str = Field(pattern=r"^(user|assistant)$")
    content: str = Field(min_length=1, max_length=1000)


class AIChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=1500)
    location: Optional[str] = Field(default=None, max_length=80)
    history: Optional[List[ChatTurn]] = None


@router.get("/status")
def get_ai_status():
    provider = NemotronProvider()
    return {
        "provider": provider.provider_name,
        "nemotron_configured": provider.is_configured,
        "mode": "nemotron_orchestrated" if provider.is_configured else "deterministic_tools_fallback",
    }


@router.post("/chat")
def ai_shopping_chat(
    payload: AIChatRequest,
    viewer: Optional[User] = Depends(get_optional_user),
    db: Session = Depends(get_db),
    _: None = Depends(rate_limit_action("ai_chat", limit=20, window_seconds=60)),
):
    history_dicts: Optional[List[Dict[str, str]]] = None
    if payload.history:
        history_dicts = [{"role": h.role, "content": h.content} for h in payload.history]

    return run_shopping_assistant(
        db,
        message=payload.message,
        location=payload.location,
        history=history_dicts,
        viewer_id=viewer.id if viewer else None,
    )
