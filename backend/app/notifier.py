"""In-app notifications: store a row per recipient (so it can be reviewed later) and also send a push (F47)."""
from sqlalchemy import select
from sqlalchemy.orm import Session

from . import push
from .models import Notification, ParentLink


def push_and_store(db: Session, school_id: int, user_ids: list[int], title: str, body: str,
                   kind: str = "general", data: dict | None = None) -> None:
    """Add an in-app Notification row for each recipient (caller commits) and fire a background push."""
    ids = list(dict.fromkeys(uid for uid in user_ids if uid))   # de-dupe, keep order
    if not ids:
        return
    data = data or {}
    for uid in ids:
        db.add(Notification(school_id=school_id, user_id=uid, kind=kind, title=title, body=body, data=data))
    db.flush()
    push.notify(ids, title, body, {**data, "kind": kind})


def parents_of(db: Session, student_ids: list[int]) -> dict[int, list[int]]:
    """Map each student id to the user ids of their linked parents."""
    out: dict[int, list[int]] = {}
    if not student_ids:
        return out
    for sid, pid in db.execute(
            select(ParentLink.student_id, ParentLink.parent_id).where(ParentLink.student_id.in_(student_ids))).all():
        out.setdefault(sid, []).append(pid)
    return out
