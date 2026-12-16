"""Account-scoped in-app notification routes."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.serializers import serialize_notification
from app.core.security import get_current_account
from app.db.base import get_db
from app.db.models import Account, Notification
from app.schemas.portal import NotificationOut


router = APIRouter(tags=["notifications"])


@router.get("/notifications", response_model=list[NotificationOut])
def list_notifications(
    unread_only: bool = False,
    account: Account = Depends(get_current_account),
    db: Session = Depends(get_db),
) -> list[NotificationOut]:
    """Return notifications belonging to the authenticated account."""
    stmt = select(Notification).where(Notification.account_id == account.id)
    if unread_only:
        stmt = stmt.where(Notification.is_read.is_(False))
    stmt = stmt.order_by(Notification.created_at.desc(), Notification.id.desc())
    items = list(db.scalars(stmt).all())
    return [serialize_notification(n) for n in items]


@router.patch("/notifications/{notification_id}/read", response_model=NotificationOut)
def mark_notification_read(
    notification_id: int,
    account: Account = Depends(get_current_account),
    db: Session = Depends(get_db),
) -> NotificationOut:
    notification = db.get(Notification, notification_id)
    if notification is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Notification {notification_id} not found",
        )
    if notification.account_id != account.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cannot modify another account's notifications",
        )
    notification.is_read = True
    db.commit()
    db.refresh(notification)
    return serialize_notification(notification)


@router.post("/notifications/read-all")
def mark_all_notifications_read(
    account: Account = Depends(get_current_account),
    db: Session = Depends(get_db),
) -> dict[str, int]:
    items = list(
        db.scalars(
            select(Notification).where(
                Notification.account_id == account.id,
                Notification.is_read.is_(False),
            )
        ).all()
    )
    for item in items:
        item.is_read = True
    db.commit()
    return {"marked_read": len(items)}
