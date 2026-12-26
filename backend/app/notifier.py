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


def parent_ids_of(db: Session, student_ids: list[int]) -> list[int]:
    """Flat, de-duplicated list of the parent user ids linked to the given students."""
    pmap = parents_of(db, list(student_ids))
    return list(dict.fromkeys(pid for lst in pmap.values() for pid in lst))


def students_and_parents(db: Session, school_id: int, class_id: int | None = None) -> list[int]:
    """User ids of active students in the school (optionally one class) plus their linked parents — the audience
    that should be alerted about a notice or homework."""
    from .models import Role, User
    q = select(User.id).where(User.school_id == school_id, User.role == Role.student, User.active.is_(True))
    if class_id is not None:
        q = q.where(User.class_id == class_id)
    sids = list(db.scalars(q).all())
    return sids + parent_ids_of(db, sids)
