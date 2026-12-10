"""In-app notifications routes."""

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.serializers import serialize_notification
from app.db.base import get_db
from app.db.models import Notification
from app.schemas.portal import NotificationOut


router = APIRouter(tags=["notifications"])


@router.get("/notifications", response_model=list[NotificationOut])
def list_notifications(
    user_id: int = Query(..., ge=1),
    unread_only: bool = False,
    db: Session = Depends(get_db),
) -> list[NotificationOut]:
    """Return notifications for a given user ordered newest first."""
    stmt = select(Notification).where(Notification.user_id == user_id)
    if unread_only:
        stmt = stmt.where(Notification.is_read.is_(False))
    stmt = stmt.order_by(Notification.created_at.desc(), Notification.id.desc())
    items = list(db.scalars(stmt).all())
    return [serialize_notification(n) for n in items]


@router.patch("/notifications/{notification_id}/read", response_model=NotificationOut)
def mark_notification_read(
    notification_id: int, db: Session = Depends(get_db)
) -> NotificationOut:
    """Mark a single notification as read."""
    notification = db.get(Notification, notification_id)
    if notification is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Notification {notification_id} not found",
        )
    notification.is_read = True
    db.commit()
    db.refresh(notification)
    return serialize_notification(notification)


@router.post("/notifications/read-all")
def mark_all_notifications_read(
    user_id: int = Query(..., ge=1), db: Session = Depends(get_db)
) -> dict[str, int]:
    """Mark all unread notifications for user_id as read."""
    items = list(
        db.scalars(
            select(Notification).where(
                Notification.user_id == user_id,
                Notification.is_read.is_(False),
            )
        ).all()
    )
    for item in items:
        item.is_read = True
    db.commit()
    return {"marked_read": len(items)}
