"""Off-site daily backup to Cloudflare R2 (mocked): the trigger endpoint's auth, per-school foldering, and keep-N
rotation. A tiny in-memory fake stands in for the S3/R2 client, so no network or credentials are needed."""
import os
import tempfile

if os.getenv("TEST_DATABASE_URL"):
    os.environ["DATABASE_URL"] = os.environ["TEST_DATABASE_URL"]
else:
    os.environ["DATABASE_URL"] = f"sqlite:///{tempfile.NamedTemporaryFile(suffix='.db', delete=False).name}"
os.environ["SEED_DEMO"] = "1"
os.environ.pop("ADMIN_PASSWORD", None)

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402


@pytest.fixture(scope="module")
def client():
    from sqlalchemy import MetaData

    from app.db import engine
    md = MetaData()
    md.reflect(bind=engine)
    md.drop_all(bind=engine)
    with TestClient(app) as c:
        yield c


class FakeR2:
    """In-memory stand-in for the S3/R2 client — only the three calls run_backups makes."""

    def __init__(self):
        self.store: dict[str, bytes] = {}

    def put_object(self, Bucket, Key, Body, **kw):
        self.store[Key] = Body

    def list_objects_v2(self, Bucket, Prefix):
        return {"Contents": [{"Key": k} for k in self.store if k.startswith(Prefix)]}

    def delete_object(self, Bucket, Key):
        self.store.pop(Key, None)


def _configure(monkeypatch):
    monkeypatch.setenv("BACKUP_TRIGGER_KEY", "s3cr3t")
    for k, v in {"R2_ENDPOINT": "https://acct.r2.cloudflarestorage.com", "R2_ACCESS_KEY_ID": "id",
                 "R2_SECRET_ACCESS_KEY": "secret", "R2_BUCKET": "prangan-backups"}.items():
        monkeypatch.setenv(k, v)


@pytest.mark.tc("TC-B-170", "Backup trigger needs the secret key and R2 config")
@pytest.mark.regression
def test_backup_trigger_auth(client, monkeypatch):
    monkeypatch.delenv("BACKUP_TRIGGER_KEY", raising=False)
    assert client.post("/ops/backup/run", headers={"X-Backup-Key": "x"}).status_code == 403   # no server key → always forbidden
    monkeypatch.setenv("BACKUP_TRIGGER_KEY", "s3cr3t")
    for k in ("R2_ENDPOINT", "R2_ACCOUNT_ID", "R2_ACCESS_KEY_ID", "R2_SECRET_ACCESS_KEY", "R2_BUCKET"):
        monkeypatch.delenv(k, raising=False)
    assert client.post("/ops/backup/run", headers={"X-Backup-Key": "wrong"}).status_code == 403
    assert client.post("/ops/backup/run", headers={"X-Backup-Key": "s3cr3t"}).status_code == 503   # right key, R2 not configured
    assert client.post("/ops/backup/run", params={"key": "s3cr3t"}).status_code == 403   # query string no longer accepted


@pytest.mark.tc("TC-B-177", "Retention trigger endpoint needs the secret key")
@pytest.mark.regression
def test_retention_trigger_auth(client, monkeypatch):
    monkeypatch.delenv("RETENTION_TRIGGER_KEY", raising=False)
    monkeypatch.delenv("BACKUP_TRIGGER_KEY", raising=False)
    assert client.post("/ops/retention/run", headers={"X-Retention-Key": "x"}).status_code == 403   # no server key → forbidden
    monkeypatch.setenv("RETENTION_TRIGGER_KEY", "r3t")
    assert client.post("/ops/retention/run", headers={"X-Retention-Key": "wrong"}).status_code == 403
    assert client.post("/ops/retention/run", params={"key": "r3t"}).status_code == 403   # query string not accepted
    r = client.post("/ops/retention/run", headers={"X-Retention-Key": "r3t"})            # right key → runs
    assert r.status_code == 200 and ("skipped" in r.json() or "deleted" in r.json())


@pytest.mark.tc("TC-B-171", "Daily backup uploads one file per school (foldered by code) and a whole-DB snapshot")
@pytest.mark.regression
def test_backup_run_uploads_per_school_and_db(client, monkeypatch):
    import io
    import json
    import zipfile

    fake = FakeR2()
    _configure(monkeypatch)
    from app import r2backup
    monkeypatch.setattr(r2backup, "_client", lambda: fake)
    r = client.post("/ops/backup/run", headers={"X-Backup-Key": "s3cr3t"})   # default what=all → schools + database
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["schools"]["backed_up"] >= 2 and not body["schools"]["errors"]
    assert body["database"]["saved"]
    for code in ("DEMO01", "DEMO02"):
        keys = [k for k in fake.store if k.startswith(f"{code}/")]
        assert len(keys) == 1 and keys[0].startswith(f"{code}/Prangan-Backup-{code}-")
        assert fake.store[keys[0]][:2] == b"PK"      # a real .xlsx is a zip
    # whole-database snapshot: one zip under _database/, with a manifest and per-table NDJSON
    db_keys = [k for k in fake.store if k.startswith("_database/")]
    assert len(db_keys) == 1 and db_keys[0].endswith(".zip")
    z = zipfile.ZipFile(io.BytesIO(fake.store[db_keys[0]]))
    assert "manifest.json" in z.namelist() and "users.ndjson" in z.namelist()
    mani = json.loads(z.read("manifest.json"))
    assert mani["tables"]["schools"] >= 2 and mani["schema_version"]


@pytest.mark.tc("TC-B-172", "Backups keep only the newest N per school")
@pytest.mark.regression
def test_backup_rotation_keeps_newest(client):
    from app import r2backup
    from app.db import SessionLocal
    fake = FakeR2()
    db = SessionLocal()
    try:
        for _ in range(5):
            r2backup.run_backups(db, client=fake, bucket="b", keep=3)
    finally:
        db.close()
    for code in ("DEMO01", "DEMO02"):
        keys = [k for k in fake.store if k.startswith(f"{code}/")]
        assert len(keys) == 3            # 5 runs, only the newest 3 kept per school


@pytest.mark.tc("TC-B-173", "Whole-database backups keep only the newest N")
@pytest.mark.regression
def test_db_backup_rotation(client):
    from app import r2backup
    from app.db import SessionLocal
    fake = FakeR2()
    db = SessionLocal()
    try:
        for _ in range(4):
            r2backup.run_db_backup(db, client=fake, bucket="b", keep=2)
    finally:
        db.close()
    keys = [k for k in fake.store if k.startswith("_database/")]
    assert len(keys) == 2            # 4 runs, only the newest 2 kept
