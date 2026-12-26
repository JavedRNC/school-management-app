"""Notices/homework expiry → auto-archive the day after the expiry date (feature: post expiry)."""
import os
import tempfile
from datetime import timedelta

if not os.getenv("TEST_DATABASE_URL") and "DATABASE_URL" not in os.environ:
    os.environ["DATABASE_URL"] = f"sqlite:///{tempfile.NamedTemporaryFile(suffix='.db', delete=False).name}"
elif os.getenv("TEST_DATABASE_URL"):
    os.environ["DATABASE_URL"] = os.environ["TEST_DATABASE_URL"]
os.environ["SEED_DEMO"] = "1"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402
from app.util import today  # noqa: E402


@pytest.fixture(scope="module")
def c():
    from sqlalchemy import MetaData
    from app.db import engine
    md = MetaData(); md.reflect(bind=engine); md.drop_all(bind=engine)
    with TestClient(app) as client:
        yield client


def login(c, lid, code="DEMO01", pw="demo123"):
    r = c.post("/auth/login", json={"school_code": code, "login_id": lid, "password": pw})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}


@pytest.mark.tc("TC-B-178", "Expired notices/homework auto-archive the day after expiry")
@pytest.mark.regression
def test_post_expiry_auto_archive(c, monkeypatch):
    monkeypatch.setenv("POST_NOTIFY", "off")          # avoid a school-wide notification fan-out in this test
    p = login(c, "principal")
    yday = (today() - timedelta(days=1)).isoformat()
    tmrw = (today() + timedelta(days=1)).isoformat()
    tdy = today().isoformat()

    expired = c.post("/posts", json={"kind": "notice", "title": "TC178 expired", "body": "", "expires_on": yday}, headers=p)
    assert expired.status_code == 200, expired.text
    assert expired.json()["expires_on"] == yday            # PostOut carries expires_on
    c.post("/posts", json={"kind": "notice", "title": "TC178 today", "body": "", "expires_on": tdy}, headers=p)   # not yet due
    c.post("/posts", json={"kind": "notice", "title": "TC178 future", "body": "", "expires_on": tmrw}, headers=p)
    c.post("/posts", json={"kind": "notice", "title": "TC178 no expiry", "body": ""}, headers=p)

    monkeypatch.setenv("RETENTION_TRIGGER_KEY", "k178")
    hdr = {"X-Retention-Key": "k178"}

    # dry run: counts the expired post but archives nothing
    dry = c.post("/ops/retention/run", params={"dry_run": "true"}, headers=hdr)
    assert dry.status_code == 200, dry.text
    assert dry.json()["archived_posts"] >= 1
    titles = {x["title"] for x in c.get("/posts", headers=p).json()}
    assert "TC178 expired" in titles, "dry run must not archive"

    # live run: only the past-expiry post is archived; today/future/none stay active
    live = c.post("/ops/retention/run", params={"dry_run": "false"}, headers=hdr)
    assert live.status_code == 200, live.text
    assert live.json()["archived_posts"] >= 1
    titles2 = {x["title"] for x in c.get("/posts", headers=p).json()}
    assert "TC178 expired" not in titles2
    assert {"TC178 today", "TC178 future", "TC178 no expiry"} <= titles2

    # archiving is reversible — the post is in the Archive list, not deleted
    archived = [x for x in c.get("/archive", headers=p).json() if x["kind"] == "post" and x["label"] == "TC178 expired"]
    assert archived, "expired post should be archived (restorable), not deleted"

    # a second live run is idempotent (nothing new to archive)
    assert c.post("/ops/retention/run", params={"dry_run": "false"}, headers=hdr).json()["archived_posts"] == 0
