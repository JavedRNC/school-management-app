"""Auto-archive notices/homework whose expiry date has passed.

A post with `expires_on` set is soft-archived (is_active=False) the day AFTER its expiry date, in the school's local
time zone. Archiving is reversible (it shows up in the Archive screen and can be restored), never a delete, and runs
regardless of the data-retention on/off switch — it is a product feature, not data pruning. Posts with no expiry are
never touched. Called from the same daily ops trigger as retention, and from the admin "Run cleanup now" button.
"""
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from .auth import audit
from .models import Post, utcnow
from .util import today


def _expired_where(ref):
    # archived the day AFTER expiry: still visible on the expiry day itself, gone from the next day on.
    return (Post.expires_on.is_not(None)) & (Post.expires_on < ref) & (Post.is_active.is_(True))


def archive_expired_posts(db: Session, *, dry_run: bool = False) -> int:
    """Archive every active post whose expiry date is before today (school-local). Returns how many were (or would be)
    archived. In dry-run it only counts. Caller need not commit — a live run commits itself."""
    ref = today()
    where = _expired_where(ref)
    if dry_run:
        return int(db.scalar(select(func.count()).select_from(Post).where(where)) or 0)
    ids = db.scalars(select(Post.id).where(where)).all()
    if not ids:
        return 0
    db.execute(update(Post).where(Post.id.in_(ids)).values(is_active=False, archived_at=utcnow(), archived_by=None))
    audit(db, None, "post.auto_archived", f"{len(ids)} expired post(s)")
    db.commit()
    return len(ids)
