"""Scheduled data retention — keeps the database bounded by pruning high-churn, low-value rows.

Controlled from the admin portal (Platform → Data cleanup), stored in the `meta` table:
  - `retention_enabled`  — master on/off. While off, the daily sweep does nothing.
  - `retention_dry_run`  — when on, the sweep only *reports* counts and deletes nothing.
Both default OFF/dry so the feature is inert and safe until an admin turns it on.

It NEVER references financial (fees/payments/receipts/subscriptions), academic (marks/exams), attendance or any
reference/config tables, so it cannot delete records that have lasting value. Day windows are env-configurable.
"""
import json
import os
from datetime import timedelta

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from .auth import audit
from .models import AuditLog, Meta, Notification, OnboardingEvent, OnboardingRequest, Poll, PollResponse, utcnow

# Default retention windows (days), overridable by env. Reviewed by Javed: notifications 60 days; financial kept forever.
DEFAULTS = {
    "NOTIF_MAX_DAYS": 60,            # delete any notification older than this (read or unread)
    "AUDIT_MAX_DAYS": 548,           # audit logs: ~18 months
    "ONBOARDING_EVENT_DAYS": 365,    # onboarding event trail, for resolved (ONBOARDED/REJECTED) requests only
    "POLL_RESPONSE_GRACE_DAYS": 180, # poll responses: this long after the poll was archived
}
RESOLVED_ONBOARDING = ("ONBOARDED", "REJECTED")

ENABLED_KEY = "retention_enabled"
DRY_RUN_KEY = "retention_dry_run"
LAST_RUN_KEY = "retention_last_run"


def _days(name: str) -> int:
    try:
        return max(1, int(os.getenv(name, str(DEFAULTS[name]))))
    except (ValueError, TypeError):
        return DEFAULTS[name]


def windows() -> dict:
    """The day windows per table, for display in the portal."""
    return {"notifications": _days("NOTIF_MAX_DAYS"), "audit_logs": _days("AUDIT_MAX_DAYS"),
            "onboarding_events": _days("ONBOARDING_EVENT_DAYS"), "poll_responses": _days("POLL_RESPONSE_GRACE_DAYS")}


# ---- settings (meta table) ----------------------------------------------------------------------------------
def _meta(db: Session, key: str) -> str | None:
    row = db.get(Meta, key)
    return row.value if row else None


def _set_meta(db: Session, key: str, value: str) -> None:
    row = db.get(Meta, key)
    if row:
        row.value = value
    else:
        db.add(Meta(key=key, value=value))


def get_settings(db: Session) -> dict:
    """Current on/off + dry-run, defaulting to OFF and dry so the feature is inert until switched on."""
    return {"enabled": _meta(db, ENABLED_KEY) == "true",
            "dry_run": _meta(db, DRY_RUN_KEY) != "false"}   # anything but an explicit "false" means dry


def set_settings(db: Session, *, enabled: bool, dry_run: bool) -> None:
    _set_meta(db, ENABLED_KEY, "true" if enabled else "false")
    _set_meta(db, DRY_RUN_KEY, "true" if dry_run else "false")


def last_run(db: Session) -> dict | None:
    raw = _meta(db, LAST_RUN_KEY)
    try:
        return json.loads(raw) if raw else None
    except (ValueError, TypeError):
        return None


# ---- the sweep ---------------------------------------------------------------------------------------------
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


def _sweep(db: Session, dry_run: bool) -> dict:
    now = utcnow()
    resolved_requests = select(OnboardingRequest.id).where(OnboardingRequest.status.in_(RESOLVED_ONBOARDING))
    archived_polls = select(Poll.id).where(
        Poll.archived_at.is_not(None), Poll.archived_at < now - timedelta(days=_days("POLL_RESPONSE_GRACE_DAYS")))
    return {
        "notifications": _purge(
            db, Notification, Notification.created_at < now - timedelta(days=_days("NOTIF_MAX_DAYS")), dry_run=dry_run),
        "audit_logs": _purge(
            db, AuditLog, AuditLog.at < now - timedelta(days=_days("AUDIT_MAX_DAYS")), dry_run=dry_run),
        "onboarding_events": _purge(
            db, OnboardingEvent,
            (OnboardingEvent.at < now - timedelta(days=_days("ONBOARDING_EVENT_DAYS")))
            & OnboardingEvent.request_id.in_(resolved_requests), dry_run=dry_run),
        "poll_responses": _purge(
            db, PollResponse, PollResponse.poll_id.in_(archived_polls), dry_run=dry_run),
    }


def run(db: Session, *, dry_run: bool | None = None, respect_enabled: bool = True, record: bool = True) -> dict:
    """Run every retention sweep. Honours the portal switch: while disabled, does nothing (unless respect_enabled
    is False, used by the admin preview). `dry_run` overrides the stored setting when given. Returns
    {"skipped": True, ...} if disabled, else {"dry_run": bool, "deleted": {table: count}}."""
    s = get_settings(db)
    if respect_enabled and not s["enabled"]:
        return {"skipped": True, "enabled": False}
    dry = s["dry_run"] if dry_run is None else dry_run
    counts = _sweep(db, dry)
    result = {"dry_run": dry, "deleted": counts}
    if record:
        _set_meta(db, LAST_RUN_KEY, json.dumps({"at": utcnow().isoformat(), **result}))
    audit(db, None, "retention", f"{'(dry-run) ' if dry else ''}" + ", ".join(f"{k}={v}" for k, v in counts.items()))
    db.commit()
    return result


def preview(db: Session) -> dict:
    """Always a dry-run, regardless of the on/off switch — lets an admin see what *would* be deleted."""
    return run(db, dry_run=True, respect_enabled=False, record=False)
