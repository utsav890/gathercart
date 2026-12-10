from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, rate_limit_action, require_moderator
from app.core.database import get_db
from app.models import (
    Comment,
    ModerationAction,
    Post,
    PriceReport,
    Product,
    ProductLink,
    Report,
    User,
)
from app.schemas.moderation import (
    ModerateReportRequest,
    ModerationActionOut,
    ReportCreateRequest,
    ReportOut,
)
from app.services.notifications import create_notification

router = APIRouter(tags=["Moderation & Safety"])


@router.post("/reports", response_model=ReportOut, status_code=status.HTTP_201_CREATED)
def submit_report(
    payload: ReportCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    _: None = Depends(rate_limit_action("submit_report", limit=15, window_seconds=60)),
):
    report = Report(
        reporter_id=current_user.id,
        target_type=payload.target_type,
        target_id=payload.target_id,
        reason=payload.reason.strip(),
        details=payload.details.strip() if payload.details else None,
        status="pending",
    )
    db.add(report)
    db.commit()
    db.refresh(report)
    return ReportOut(
        id=report.id,
        reporter_id=report.reporter_id,
        reporter_username=current_user.username,
        target_type=report.target_type,
        target_id=report.target_id,
        reason=report.reason,
        details=report.details,
        status=report.status,
        created_at=report.created_at,
        updated_at=report.updated_at,
    )


@router.get("/admin/reports", response_model=List[ReportOut])
def list_reports(
    status_filter: Optional[str] = Query(default="pending", pattern=r"^(pending|resolved|dismissed|all)$"),
    moderator: User = Depends(require_moderator),
    db: Session = Depends(get_db),
):
    stmt = select(Report)
    if status_filter and status_filter != "all":
        stmt = stmt.where(Report.status == status_filter)
    reports = db.scalars(stmt.order_by(desc(Report.created_at)).limit(100)).all()
    out: List[ReportOut] = []
    for r in reports:
        reporter = db.get(User, r.reporter_id)
        out.append(
            ReportOut(
                id=r.id,
                reporter_id=r.reporter_id,
                reporter_username=reporter.username if reporter else "unknown",
                target_type=r.target_type,
                target_id=r.target_id,
                reason=r.reason,
                details=r.details,
                status=r.status,
                created_at=r.created_at,
                updated_at=r.updated_at,
            )
        )
    return out


@router.post("/admin/reports/{report_id}/moderate", response_model=ModerationActionOut)
def moderate_report(
    report_id: str,
    payload: ModerateReportRequest,
    moderator: User = Depends(require_moderator),
    db: Session = Depends(get_db),
):
    report = db.get(Report, report_id)
    if not report:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report not found.")

    action = payload.action
    if action == "remove_product":
        prod = db.get(Product, report.target_id)
        if prod:
            prod.is_removed = True
    elif action == "remove_link":
        links = db.scalars(select(ProductLink).where(ProductLink.product_id == report.target_id)).all()
        for l in links:
            l.is_removed = True
    elif action == "remove_post":
        post = db.get(Post, report.target_id)
        if post:
            post.is_removed = True
    elif action == "remove_comment":
        comment = db.get(Comment, report.target_id)
        if comment:
            comment.is_removed = True
    elif action == "suspend_user":
        target_user = db.get(User, report.target_id)
        if target_user:
            target_user.is_suspended = True
            create_notification(
                db,
                user_id=target_user.id,
                actor_id=moderator.id,
                notif_type="moderation",
                title="Account suspended",
                body=payload.reason,
            )
    elif action == "unsuspend_user":
        target_user = db.get(User, report.target_id)
        if target_user:
            target_user.is_suspended = False
    elif action == "flag_price":
        pr = db.get(PriceReport, report.target_id)
        if pr:
            pr.is_flagged = True

    report.status = "dismissed" if action == "dismiss_report" else "resolved"

    log = ModerationAction(
        moderator_id=moderator.id,
        report_id=report.id,
        target_type=report.target_type,
        target_id=report.target_id,
        action=action,
        reason=payload.reason.strip(),
    )
    db.add(log)
    db.commit()
    db.refresh(log)

    return ModerationActionOut(
        id=log.id,
        moderator_id=log.moderator_id,
        moderator_username=moderator.username,
        report_id=log.report_id,
        target_type=log.target_type,
        target_id=log.target_id,
        action=log.action,
        reason=log.reason,
        created_at=log.created_at,
    )


@router.get("/admin/actions", response_model=List[ModerationActionOut])
def list_moderation_actions(
    moderator: User = Depends(require_moderator),
    db: Session = Depends(get_db),
):
    logs = db.scalars(select(ModerationAction).order_by(desc(ModerationAction.created_at)).limit(100)).all()
    out: List[ModerationActionOut] = []
    for l in logs:
        mod = db.get(User, l.moderator_id)
        out.append(
            ModerationActionOut(
                id=l.id,
                moderator_id=l.moderator_id,
                moderator_username=mod.username if mod else "unknown",
                report_id=l.report_id,
                target_type=l.target_type,
                target_id=l.target_id,
                action=l.action,
                reason=l.reason,
                created_at=l.created_at,
            )
        )
    return out


@router.post("/admin/users/{user_id}/suspend")
def suspend_user(
    user_id: str,
    reason: str = Query(default="Policy violation", min_length=3),
    moderator: User = Depends(require_moderator),
    db: Session = Depends(get_db),
):
    target = db.get(User, user_id)
    if not target:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")
    if target.role == "admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Cannot suspend an administrator.")

    target.is_suspended = True
    db.add(
        ModerationAction(
            moderator_id=moderator.id,
            target_type="user",
            target_id=target.id,
            action="suspend_user",
            reason=reason,
        )
    )
    db.commit()
    return {"user_id": target.id, "is_suspended": True}


@router.post("/admin/users/{user_id}/unsuspend")
def unsuspend_user(
    user_id: str,
    reason: str = Query(default="Suspension lifted", min_length=3),
    moderator: User = Depends(require_moderator),
    db: Session = Depends(get_db),
):
    target = db.get(User, user_id)
    if not target:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")

    target.is_suspended = False
    db.add(
        ModerationAction(
            moderator_id=moderator.id,
            target_type="user",
            target_id=target.id,
            action="unsuspend_user",
            reason=reason,
        )
    )
    db.commit()
    return {"user_id": target.id, "is_suspended": False}
