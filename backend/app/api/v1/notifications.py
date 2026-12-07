from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.notification import NotificationOut
from app.services import notification_service

router = APIRouter(prefix="/notifications", tags=["notifications"])


@router.get("", response_model=list[NotificationOut])
def list_notifications(
    limit: int = Query(30, ge=1, le=100),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    """Get recent system notifications."""
    return notification_service.list_notifications(db, limit=limit)


@router.post("/{notification_id}/read", response_model=NotificationOut | None)
def mark_read(
    notification_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    """Mark a notification as read."""
    return notification_service.mark_as_read(db, notification_id)


@router.post("/read-all")
def mark_all_read(
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    """Mark all unread notifications as read."""
    count = notification_service.mark_all_as_read(db)
    return {"status": "ok", "marked_read": count}
