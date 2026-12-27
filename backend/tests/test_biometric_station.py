"""Biometric staff attendance F56 Phase 2: the shared office scanner station. The station client authenticates with
an issued key (not a user token); its vendor SDK matches locally and sends us a template reference, which we map to an
enrolled staff member and mark attendance for. No raw biometrics reach the server."""
import os
import tempfile

if not os.getenv("TEST_DATABASE_URL") and "DATABASE_URL" not in os.environ:
    os.environ["DATABASE_URL"] = f"sqlite:///{tempfile.NamedTemporaryFile(suffix='.db', delete=False).name}"
elif os.getenv("TEST_DATABASE_URL"):
    os.environ["DATABASE_URL"] = os.environ["TEST_DATABASE_URL"]
os.environ["SEED_DEMO"] = "1"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402


@pytest.fixture(scope="module")
def c():
    from sqlalchemy import MetaData

    from app.db import engine
    md = MetaData()
    md.reflect(bind=engine)
    md.drop_all(bind=engine)
    with TestClient(app) as client:
        _open_school()
        yield client


def _open_school():
    from sqlalchemy import delete, select

    from app.db import SessionLocal
    from app.models import Holiday, School
    with SessionLocal() as db:
        s = db.scalar(select(School).where(School.code == "DEMO01"))
        s.working_days = [0, 1, 2, 3, 4, 5, 6]
        db.execute(delete(Holiday).where(Holiday.school_id == s.id))
        db.commit()


def login(c, lid, pw="demo123", code="DEMO01"):
    r = c.post("/auth/login", json={"school_code": code, "login_id": lid, "password": pw})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}


def uid(c, ph, login_id):
    return next(u["id"] for u in c.get("/users?role=teacher", headers=ph).json() if u["login_id"] == login_id)


def sk(key):
    return {"X-Station-Key": key}


@pytest.mark.tc("TC-B-195", "Principal creates a station (key shown once) and manages it")
@pytest.mark.regression
def test_station_management(c):
    ph = login(c, "principal")
    r = c.post("/biometric/stations", headers=ph, json={"label": "Office gate"})
    assert r.status_code == 200 and r.json()["key"] and r.json()["label"] == "Office gate"
    sid = r.json()["id"]
    assert any(s["id"] == sid for s in c.get("/biometric/stations", headers=ph).json())
    # a teacher cannot manage stations
    assert c.get("/biometric/stations", headers=login(c, "T001")).status_code == 403
    assert c.post("/biometric/stations", headers=login(c, "T001"), json={"label": "x"}).status_code == 403
    assert c.post(f"/biometric/stations/{sid}/revoke", headers=ph).status_code == 200
    # a revoked station's key no longer works
    assert c.post("/biometric/station/scan", headers=sk(r.json()["key"]), json={"reference": "x"}).status_code == 401


@pytest.mark.tc("TC-B-196", "Station scan marks a check-in then a check-out for the enrolled staff member")
@pytest.mark.regression
def test_station_scan_marks_attendance(c):
    ph = login(c, "principal")
    assert c.put("/biometric/settings", headers=ph, json={"source": "scanner"}).status_code == 200
    key = c.post("/biometric/stations", headers=ph, json={"label": "Gate 2"}).json()["key"]
    tid = uid(c, ph, "T001")
    # the station enrols the staff member with the vendor template reference it captured
    assert c.post("/biometric/station/enrol", headers=sk(key), json={"user_id": tid, "reference": "tpl-T001"}).status_code == 200
    assert any(e["user_id"] == tid for e in c.get("/biometric/enrolments", headers=ph).json())
    # first scan = check-in, second = check-out, third = already done
    assert c.post("/biometric/station/scan", headers=sk(key), json={"reference": "tpl-T001"}).json()["action"] == "in"
    assert c.post("/biometric/station/scan", headers=sk(key), json={"reference": "tpl-T001"}).json()["action"] == "out"
    assert c.post("/biometric/station/scan", headers=sk(key), json={"reference": "tpl-T001"}).status_code == 409


@pytest.mark.tc("TC-B-197", "Station scan rejects a bad key, an unknown fingerprint, and non-scanner schools")
@pytest.mark.regression
def test_station_scan_guards(c):
    ph = login(c, "principal")
    assert c.put("/biometric/settings", headers=ph, json={"source": "scanner"}).status_code == 200
    key = c.post("/biometric/stations", headers=ph, json={"label": "Gate 3"}).json()["key"]
    # no key / wrong key
    assert c.post("/biometric/station/scan", json={"reference": "whatever"}).status_code == 401
    assert c.post("/biometric/station/scan", headers=sk("not-a-real-key"), json={"reference": "whatever"}).status_code == 401
    # a reference nobody is enrolled with
    assert c.post("/biometric/station/scan", headers=sk(key), json={"reference": "ghost"}).status_code == 404
    # enrolment can be removed by the principal, after which the scan is refused
    tid = uid(c, ph, "T002")
    assert c.post("/biometric/station/enrol", headers=sk(key), json={"user_id": tid, "reference": "tpl-T002"}).status_code == 200
    assert c.post(f"/biometric/enrolments/{tid}/remove", headers=ph).status_code == 200
    assert c.post("/biometric/station/scan", headers=sk(key), json={"reference": "tpl-T002"}).status_code == 404
    # when the school isn't in scanner mode, scanning is refused even with a valid key + enrolment
    assert c.post("/biometric/station/enrol", headers=sk(key), json={"user_id": tid, "reference": "tpl-T002b"}).status_code == 200
    assert c.put("/biometric/settings", headers=ph, json={"source": "off"}).status_code == 200
    r = c.post("/biometric/station/scan", headers=sk(key), json={"reference": "tpl-T002b"})
    assert r.status_code == 400 and "station" in r.json()["detail"].lower()


@pytest.mark.tc("TC-B-198", "A station key only reaches its own school's staff")
@pytest.mark.regression
def test_station_tenant_isolation(c):
    ph = login(c, "principal")
    key = c.post("/biometric/stations", headers=ph, json={"label": "Gate 4"}).json()["key"]
    # DEMO02's principal and a DEMO02 teacher
    other = next((u for u in c.get("/users?role=teacher", headers=login(c, "principal", code="DEMO02")).json()), None)
    assert other is not None
    r = c.post("/biometric/station/enrol", headers=sk(key), json={"user_id": other["id"], "reference": "x"})
    assert r.status_code == 404   # a DEMO01 station cannot enrol a DEMO02 user
