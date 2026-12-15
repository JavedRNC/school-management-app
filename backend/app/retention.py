"""Scheduled data retention — keeps the database bounded by pruning high-churn, low-value rows.

Fired daily by the ops scheduler (see /ops/retention/run). It is a **no-op reporter until switched on**:
while RETENTION_DRY_RUN is true (the default), it only *counts* the rows it would delete and deletes nothing,
so the volumes can be reviewed before anything is removed. Set RETENTION_DRY_RUN=false to let it delete.

It NEVER references financial (fees/payments/receipts/subscriptions), academic (marks/exams), attendance or any
reference/config tables, so it cannot delete records that have lasting value. Windows are env-configurable.
"""
import os
from datetime import timedelta

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from .auth import audit
from .models import AuditLog, Notification, OnboardingEvent, OnboardingRequest, Poll, PollResponse, utcnow

# Default retention windows (days), overridable by env. Reviewed by Javed: notifications 60 days; financial kept forever.
DEFAULTS = {
    "NOTIF_MAX_DAYS": 60,            # delete any notification older than this (read or unread)
    "AUDIT_MAX_DAYS": 548,           # audit logs: ~18 months
    "ONBOARDING_EVENT_DAYS": 365,    # onboarding event trail, for resolved (ONBOARDED/REJECTED) requests only
    "POLL_RESPONSE_GRACE_DAYS": 180, # poll responses: this long after the poll was archived
}
RESOLVED_ONBOARDING = ("ONBOARDED", "REJECTED")


def _days(name: str) -> int:
    try:
        return max(1, int(os.getenv(name, str(DEFAULTS[name]))))
    except (ValueError, TypeError):
        return DEFAULTS[name]


def dry_run_default() -> bool:
    """True unless RETENTION_DRY_RUN is explicitly falsey — so it ships safe (reports, never deletes) by default."""
    return os.getenv("RETENTION_DRY_RUN", "true").strip().lower() not in ("false", "0", "no", "off")


def _purge(db: Session, model, where, *, dry_run: bool, batch: int = 5000) -> int:
    """Delete rows matching `where` in id-sized batches (short transactions, no long table locks on Neon).
    In dry-run, counts the matches and deletes nothing."""
    if dry_run:
        return int(db.scalar(select(func.count()).select_from(model).where(where)) or 0)
    total = 0
    while True:
        ids = db.scalars(select(model.id).where(where).limit(batch)).all()
        if not ids:
            break
        db.execute(delete(model).where(model.id.in_(ids)))
        db.commit()
        total += len(ids)
    return total


def run(db: Session, *, dry_run: bool | None = None) -> dict:
    """Run every retention sweep. Returns {"dry_run": bool, "deleted": {table: count}}."""
    dry = dry_run_default() if dry_run is None else dry_run
    now = utcnow()

    resolved_requests = select(OnboardingRequest.id).where(OnboardingRequest.status.in_(RESOLVED_ONBOARDING))
    archived_polls = select(Poll.id).where(
        Poll.archived_at.is_not(None), Poll.archived_at < now - timedelta(days=_days("POLL_RESPONSE_GRACE_DAYS")))

    counts = {
        "notifications": _purge(
            db, Notification, Notification.created_at < now - timedelta(days=_days("NOTIF_MAX_DAYS")), dry_run=dry),
        "audit_logs": _purge(
            db, AuditLog, AuditLog.at < now - timedelta(days=_days("AUDIT_MAX_DAYS")), dry_run=dry),
        "onboarding_events": _purge(
            db, OnboardingEvent,
            (OnboardingEvent.at < now - timedelta(days=_days("ONBOARDING_EVENT_DAYS")))
            & OnboardingEvent.request_id.in_(resolved_requests), dry_run=dry),
        "poll_responses": _purge(
            db, PollResponse, PollResponse.poll_id.in_(archived_polls), dry_run=dry),
    }
    audit(db, None, "retention",
          f"{'(dry-run) ' if dry else ''}" + ", ".join(f"{k}={v}" for k, v in counts.items()))
    db.commit()
    return {"dry_run": dry, "deleted": counts}
