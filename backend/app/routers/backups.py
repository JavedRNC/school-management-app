"""Fires the daily off-site backup. Called by an external scheduler (cron-job.org / Cloudflare Worker) with a secret
key, so it is not behind a user login. Safe to call repeatedly; it is a no-op when R2 isn't configured."""
import hmac
import os

from fastapi import APIRouter, Depends, Header, HTTPException, Query
from sqlalchemy.orm import Session

from .. import autoarchive, retention
from ..db import get_db
from ..r2backup import is_configured, run

router = APIRouter(prefix="/ops", tags=["ops"])


@router.post("/backup/run")
def backup_run(what: str = Query("all", pattern="^(all|schools|db|database)$"),
               x_backup_key: str | None = Header(None), db: Session = Depends(get_db)):
    """Fired daily by the scheduler. what=all runs the per-school Excel backups (keep 10) and the whole-database
    snapshot (keep ~30). Protected by BACKUP_TRIGGER_KEY, sent in the X-Backup-Key header only (never the query
    string, which can leak into proxy and access logs). The key is compared in constant time."""
    secret = os.getenv("BACKUP_TRIGGER_KEY")
    if not secret or not x_backup_key or not hmac.compare_digest(x_backup_key, secret):
        raise HTTPException(403, "Forbidden")
    if not is_configured():
        raise HTTPException(503, "Backups are not configured (R2 environment variables are missing)")
    return run(db, what=what)


@router.post("/retention/run")
def retention_run(dry_run: bool | None = Query(None),
                  x_retention_key: str | None = Header(None),
                  x_backup_key: str | None = Header(None),
                  db: Session = Depends(get_db)):
    """Daily data-retention sweep — prunes old notifications, audit logs, onboarding events and poll responses so
    the database stays bounded. Never touches financial, academic, attendance or reference data. Protected by
    RETENTION_TRIGGER_KEY (falls back to BACKUP_TRIGGER_KEY), sent in the X-Retention-Key header (never the query
    string). Ships in dry-run (reports counts, deletes nothing) until RETENTION_DRY_RUN=false; pass ?dry_run=false
    to force a real run. Call it right after the daily backup so anything it deletes is already backed up."""
    secret = os.getenv("RETENTION_TRIGGER_KEY") or os.getenv("BACKUP_TRIGGER_KEY")
    provided = x_retention_key or x_backup_key
    if not secret or not provided or not hmac.compare_digest(provided, secret):
        raise HTTPException(403, "Forbidden")
    # Auto-archive expired notices/homework always runs live (a product feature, not gated by the retention switch);
    # only an explicit ?dry_run=true makes it report-only, for testing.
    archived = autoarchive.archive_expired_posts(db, dry_run=dry_run is True)
    res = retention.run(db, dry_run=dry_run)
    return {**res, "archived_posts": archived}
