from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


class ReportCreateRequest(BaseModel):
    target_type: str = Field(pattern=r"^(product|post|comment|user|price_report)$")
    target_id: str
    reason: str = Field(min_length=3, max_length=120)
    details: Optional[str] = Field(default=None, max_length=1000)


class ReportOut(BaseModel):
    id: str
    reporter_id: str
    reporter_username: str
    target_type: str
    target_id: str
    reason: str
    details: Optional[str] = None
    status: str
    created_at: datetime
    updated_at: datetime


class ModerateReportRequest(BaseModel):
    action: str = Field(
        pattern=r"^(remove_product|remove_link|remove_post|remove_comment|suspend_user|unsuspend_user|flag_price|dismiss_report)$"
    )
    reason: str = Field(min_length=3, max_length=500)


class ModerationActionOut(BaseModel):
    id: str
    moderator_id: str
    moderator_username: str
    report_id: Optional[str] = None
    target_type: str
    target_id: str
    action: str
    reason: str
    created_at: datetime
