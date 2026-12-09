"""In-app notification inbox: list a user's notifications and mark them read (F47)."""
from fastapi import APIRouter, Depends
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from ..auth import current_user
from ..db import get_db
from ..models import Notification, User, utcnow
from ..schemas import NotificationOut, NotificationReadIn

router = APIRouter(tags=["notifications"])


@router.get("/notifications")
def list_notifications(limit: int = 30, user: User = Depends(current_user), db: Session = Depends(get_db)):
    limit = max(1, min(limit, 100))
    rows = db.scalars(select(Notification).where(Notification.user_id == user.id)
                      .order_by(Notification.created_at.desc()).limit(limit)).all()
    unread = db.scalar(select(func.count()).select_from(Notification)
                       .where(Notification.user_id == user.id, Notification.read_at.is_(None))) or 0
    return {"unread": unread, "items": [
        NotificationOut(id=n.id, kind=n.kind, title=n.title, body=n.body, data=n.data or {},
                        created_at=n.created_at, read=n.read_at is not None) for n in rows]}


@router.post("/notifications/read")
def mark_read(body: NotificationReadIn | None = None, user: User = Depends(current_user), db: Session = Depends(get_db)):
    q = update(Notification).where(Notification.user_id == user.id, Notification.read_at.is_(None))
    if body and body.ids:
        q = q.where(Notification.id.in_(body.ids))
    db.execute(q.values(read_at=utcnow()))
    db.commit()
    return {"ok": True}
