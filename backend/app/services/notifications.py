from typing import Optional

from sqlalchemy.orm import Session

from app.models.social import Notification


def create_notification(
    db: Session,
    *,
    user_id: str,
    actor_id: Optional[str],
    notif_type: str,
    title: str,
    body: Optional[str] = None,
    target_type: Optional[str] = None,
    target_id: Optional[str] = None,
) -> Optional[Notification]:
    """Create a notification for a user unless the actor is the user themselves."""
    if actor_id and user_id == actor_id:
        return None
    notif = Notification(
        user_id=user_id,
        actor_id=actor_id,
        type=notif_type,
        title=title,
        body=body,
        target_type=target_type,
        target_id=target_id,
    )
    db.add(notif)
    return notif
