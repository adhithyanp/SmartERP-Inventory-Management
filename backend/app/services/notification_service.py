from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.models.notification import Notification


def create_notification(
    db: Session,
    title: str,
    message: str,
    category: str = "CUSTOMER_ORDER",
    link: str | None = None,
    target_role: str | None = None,
) -> Notification:
    notif = Notification(
        title=title,
        message=message,
        category=category,
        link=link,
        target_role=target_role,
        is_read=False,
    )
    db.add(notif)
    db.commit()
    db.refresh(notif)
    return notif


def list_notifications(db: Session, limit: int = 30) -> list[Notification]:
    stmt = select(Notification).order_by(desc(Notification.created_at)).limit(limit)
    return list(db.scalars(stmt).all())


def mark_as_read(db: Session, notification_id: int) -> Notification | None:
    notif = db.get(Notification, notification_id)
    if notif:
        notif.is_read = True
        db.commit()
        db.refresh(notif)
    return notif


def mark_all_as_read(db: Session) -> int:
    stmt = select(Notification).where(Notification.is_read.is_(False))
    unread = db.scalars(stmt).all()
    for n in unread:
        n.is_read = True
    db.commit()
    return len(unread)
