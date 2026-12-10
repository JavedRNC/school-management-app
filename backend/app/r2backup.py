"""Daily off-site backups to Cloudflare R2 (S3-compatible): one Excel per school, newest N kept per school folder.

Everything is driven by environment variables, so the feature is a safe no-op when they are unset — local dev and the
test suite run without R2, and nothing here is committed. Credentials live only in the server's environment:
    R2_ACCESS_KEY_ID, R2_SECRET_ACCESS_KEY, R2_BUCKET, and R2_ENDPOINT (or R2_ACCOUNT_ID).
    BACKUP_TRIGGER_KEY protects the endpoint that fires a run; BACKUP_KEEP (default 10) is how many to keep per school.
"""
import logging
import os
from datetime import date, datetime, time, timezone

from sqlalchemy import select

from .databook import export_workbook
from .models import School

log = logging.getLogger("backup")

XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def keep_count() -> int:
    try:
        return max(1, int(os.getenv("BACKUP_KEEP", "10")))
    except ValueError:
        return 10


def is_configured() -> bool:
    have_creds = all(os.getenv(k) for k in ("R2_ACCESS_KEY_ID", "R2_SECRET_ACCESS_KEY", "R2_BUCKET"))
    return have_creds and bool(os.getenv("R2_ENDPOINT") or os.getenv("R2_ACCOUNT_ID"))


def _endpoint() -> str:
    return os.getenv("R2_ENDPOINT") or f"https://{os.getenv('R2_ACCOUNT_ID')}.r2.cloudflarestorage.com"


def _client():
    import boto3                              # imported lazily: the dep is only needed when R2 is actually configured
    from botocore.config import Config
    return boto3.client("s3", endpoint_url=_endpoint(),
                        aws_access_key_id=os.getenv("R2_ACCESS_KEY_ID"),
                        aws_secret_access_key=os.getenv("R2_SECRET_ACCESS_KEY"),
                        config=Config(signature_version="s3v4", region_name="auto"))


def _prune(client, bucket: str, prefix: str, keep: int) -> int:
    """Keep only the newest `keep` objects under `prefix`; delete the rest (names are timestamped, so they sort by age)."""
    objs = client.list_objects_v2(Bucket=bucket, Prefix=prefix).get("Contents", [])
    keys = sorted(o["Key"] for o in objs)
    old = keys[:-keep] if keep > 0 else []
    for k in old:
        client.delete_object(Bucket=bucket, Key=k)
    return len(old)


def run_backups(db, client=None, bucket: str | None = None, keep: int | None = None) -> dict:
    """Back up every school to '<school_code>/Prangan-Backup-<code>-<timestamp>.xlsx', then keep the newest `keep` each.
    Pass `client`/`bucket` to use a specific store (the tests inject a fake); otherwise they come from the environment."""
    bucket = bucket or os.getenv("R2_BUCKET")
    keep = keep_count() if keep is None else keep
    if client is None:
        if not is_configured():
            return {"ok": False, "configured": False, "backed_up": 0, "pruned": 0, "errors": []}
        client = _client()
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d_%H%M%S_%f")
    done, pruned, errors = 0, 0, []
    for s in db.scalars(select(School).order_by(School.id)):
        try:
            data = export_workbook(db, s, "backup")
            client.put_object(Bucket=bucket, Key=f"{s.code}/Prangan-Backup-{s.code}-{stamp}.xlsx", Body=data, ContentType=XLSX)
            pruned += _prune(client, bucket, f"{s.code}/", keep)
            done += 1
        except Exception as e:                  # noqa: BLE001 — one school failing must never stop the others
            log.exception("backup failed for school %s", s.code)
            errors.append({"school": s.code, "error": str(e)})
    log.warning("R2 backup: %d school(s) saved, %d old file(s) pruned, %d error(s)", done, pruned, len(errors))
    return {"ok": not errors, "configured": True, "backed_up": done, "pruned": pruned, "errors": errors}


# ----------------------------------------------------------------- whole-database backup (kept ~30 days)
def db_keep_count() -> int:
    try:
        return max(1, int(os.getenv("DB_BACKUP_KEEP", "30")))
    except ValueError:
        return 30


def _enc(v):
    import base64
    import decimal
    if isinstance(v, (datetime, date, time)):
        return v.isoformat()
    if isinstance(v, decimal.Decimal):
        return float(v)
    if isinstance(v, (bytes, bytearray, memoryview)):
        return {"__b64__": base64.b64encode(bytes(v)).decode()}
    return v


def db_dump_bytes() -> bytes:
    """A portable logical snapshot of the WHOLE database: a .zip with one NDJSON file per table plus a manifest.
    Works on Postgres and SQLite with no external tools; restorable by re-inserting the rows."""
    import io
    import json
    import zipfile

    from .db import engine
    from .migrate import SCHEMA_VERSION
    from .models import Base

    buf = io.BytesIO()
    manifest = {"created": datetime.now(timezone.utc).isoformat(), "dialect": engine.dialect.name,
                "schema_version": SCHEMA_VERSION, "tables": {}}
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z, engine.connect() as conn:
        for table in Base.metadata.tables.values():      # every table; order doesn't matter for a logical snapshot
            n, lines = 0, []
            for row in conn.execute(table.select()):
                lines.append(json.dumps({k: _enc(val) for k, val in row._mapping.items()}))
                n += 1
            z.writestr(f"{table.name}.ndjson", "\n".join(lines))
            manifest["tables"][table.name] = n
        z.writestr("manifest.json", json.dumps(manifest, indent=2))
    return buf.getvalue()


def run_db_backup(db, client=None, bucket: str | None = None, keep: int | None = None) -> dict:
    """Snapshot the whole database to '_database/Prangan-DB-<timestamp>.zip', then keep the newest `keep` (≈30 days)."""
    bucket = bucket or os.getenv("R2_BUCKET")
    keep = db_keep_count() if keep is None else keep
    if client is None:
        if not is_configured():
            return {"ok": False, "configured": False, "saved": False, "pruned": 0}
        client = _client()
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d_%H%M%S_%f")
    try:
        data = db_dump_bytes()
        client.put_object(Bucket=bucket, Key=f"_database/Prangan-DB-{stamp}.zip", Body=data, ContentType="application/zip")
        pruned = _prune(client, bucket, "_database/", keep)
        log.warning("R2 DB backup: %d bytes saved, %d old file(s) pruned", len(data), pruned)
        return {"ok": True, "configured": True, "saved": True, "bytes": len(data), "pruned": pruned}
    except Exception as e:                      # noqa: BLE001
        log.exception("DB backup failed")
        return {"ok": False, "configured": True, "saved": False, "error": str(e)}


def run(db, what: str = "all", client=None, bucket: str | None = None) -> dict:
    """Run the requested backups: 'schools' (per-school Excel, keep 10), 'db' (whole database, keep ~30), or 'all'."""
    out = {"what": what, "configured": True if client is not None else is_configured(), "ok": True}
    if what in ("all", "schools"):
        out["schools"] = run_backups(db, client=client, bucket=bucket)
        out["ok"] = out["ok"] and out["schools"].get("ok", False)
    if what in ("all", "db", "database"):
        out["database"] = run_db_backup(db, client=client, bucket=bucket)
        out["ok"] = out["ok"] and out["database"].get("ok", False)
    return out
