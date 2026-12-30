"""Biometric staff attendance (F56): school source setting, device registration + principal approval (one active per
staff), signed single-use challenge enforced at check-in/out, and the off/scanner modes. The phone's signing is done
here with a real ed25519 key, so the server's actual verification path is exercised (no mock)."""
import base64
import io
import os
import tempfile

if not os.getenv("TEST_DATABASE_URL") and "DATABASE_URL" not in os.environ:
    os.environ["DATABASE_URL"] = f"sqlite:///{tempfile.NamedTemporaryFile(suffix='.db', delete=False).name}"
elif os.getenv("TEST_DATABASE_URL"):
    os.environ["DATABASE_URL"] = os.environ["TEST_DATABASE_URL"]
os.environ["SEED_DEMO"] = "1"

import pytest  # noqa: E402
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey  # noqa: E402
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat  # noqa: E402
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
        _allow_all_days()
        yield client


def _allow_all_days():
    """Make DEMO01 a 7-day school with no holidays, so check-in is never blocked by the weekday or a seeded vacation
    on the day the suite happens to run."""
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


def keypair():
    sk = Ed25519PrivateKey.generate()
    pub = sk.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
    return sk, base64.b64encode(pub).decode()


def sign(sk, challenge: str) -> str:
    return base64.b64encode(sk.sign(challenge.encode())).decode()


def set_source(c, src):
    assert c.put("/biometric/settings", headers=login(c, "principal"), json={"source": src}).status_code == 200


def geo(c, h, sig=None):
    s = c.get("/staff-attendance/settings", headers=h).json()
    body = {"lat": s.get("lat") or 0.0, "lng": s.get("lng") or 0.0, "accuracy": 8.0, "mocked": False}
    if sig is not None:
        body["signature"] = sig
    return body


def enrol(c, lid):
    """Register + principal-approve a device for a teacher; return (headers, private key)."""
    h = login(c, lid)
    sk, pub = keypair()
    r = c.post("/biometric/devices", headers=h, json={"label": f"{lid} phone", "platform": "android", "public_key": pub, "key_alg": "ed25519"})
    assert r.status_code == 200, r.text
    dev_id = r.json()["id"]
    assert c.post(f"/biometric/devices/{dev_id}/approve", headers=login(c, "principal")).status_code == 200
    return h, sk, dev_id


# ============================================================ settings
@pytest.mark.tc("TC-B-190", "Biometric source is school-wide and only a manager can set it")
@pytest.mark.regression
def test_biometric_settings(c):
    ph = login(c, "principal")
    assert c.get("/biometric/settings", headers=ph).json()["source"] == "off"
    assert c.put("/biometric/settings", headers=ph, json={"source": "phone"}).json()["source"] == "phone"
    # a teacher may read it but not change it
    th = login(c, "T001")
    assert c.get("/biometric/settings", headers=th).json()["source"] == "phone"
    assert c.put("/biometric/settings", headers=th, json={"source": "off"}).status_code == 403
    assert c.put("/biometric/settings", headers=ph, json={"source": "nonsense"}).status_code == 422


# ============================================================ device lifecycle + one active per staff
@pytest.mark.tc("TC-B-191", "Device registers pending, principal approves, only one active per staff")
@pytest.mark.regression
def test_device_lifecycle(c):
    h = login(c, "T002")
    sk, pub = keypair()
    r = c.post("/biometric/devices", headers=h, json={"label": "Redmi", "platform": "android", "public_key": pub})
    assert r.status_code == 200 and r.json()["status"] == "pending"
    dev_id = r.json()["id"]
    assert c.get("/biometric/devices/me", headers=h).json()["status"] == "pending"
    # a bad key is rejected up front
    assert c.post("/biometric/devices", headers=h, json={"public_key": "not-base64!!"}).status_code == 400
    # principal sees it pending and approves
    ph = login(c, "principal")
    assert any(d["id"] == dev_id and d["staff"] for d in c.get("/biometric/devices", headers=ph).json())
    assert c.post(f"/biometric/devices/{dev_id}/approve", headers=ph).status_code == 200
    assert c.get("/biometric/devices/me", headers=h).json()["status"] == "active"
    # a second registration is refused while one is active (one device per staff)
    _, pub2 = keypair()
    assert c.post("/biometric/devices", headers=h, json={"public_key": pub2}).status_code == 409
    # challenge works once approved
    assert c.post("/biometric/challenge", headers=h).json()["expires_in"] == 120
    # revoke frees the slot; a new device can then be registered + approved
    assert c.post(f"/biometric/devices/{dev_id}/revoke", headers=ph).status_code == 200
    r2 = c.post("/biometric/devices", headers=h, json={"public_key": pub2})
    assert r2.status_code == 200
    assert c.post(f"/biometric/devices/{r2.json()['id']}/approve", headers=ph).status_code == 200


# ============================================================ signed check-in / out
@pytest.mark.tc("TC-B-192", "Phone mode: a valid signed challenge marks attendance; the challenge is single-use")
@pytest.mark.regression
def test_signed_checkin(c):
    set_source(c, "phone")
    h, sk, _ = enrol(c, "T003")
    ch = c.post("/biometric/challenge", headers=h).json()["challenge"]
    assert c.post("/staff-attendance/check-in", headers=h, json=geo(c, h, sign(sk, ch))).status_code == 200
    # reusing the same signature for check-out fails — the challenge was consumed
    assert c.post("/staff-attendance/check-out", headers=h, json=geo(c, h, sign(sk, ch))).status_code == 400
    # a fresh challenge lets check-out through
    ch2 = c.post("/biometric/challenge", headers=h).json()["challenge"]
    assert c.post("/staff-attendance/check-out", headers=h, json=geo(c, h, sign(sk, ch2))).status_code == 200


@pytest.mark.tc("TC-B-193", "Phone mode rejects a missing, wrong, or deviceless signature")
@pytest.mark.regression
def test_bad_signatures(c):
    set_source(c, "phone")
    h, sk, _ = enrol(c, "T004")
    ch = c.post("/biometric/challenge", headers=h).json()["challenge"]
    assert c.post("/staff-attendance/check-in", headers=h, json=geo(c, h)).status_code == 400          # no signature
    other, _ = keypair()
    assert c.post("/staff-attendance/check-in", headers=h, json=geo(c, h, sign(other, ch))).status_code == 403  # wrong key
    # a staff member with no approved device can't even get a challenge
    nh = login(c, "T005")
    assert c.post("/biometric/challenge", headers=nh).status_code == 403
    assert c.post("/staff-attendance/check-in", headers=nh, json=geo(c, nh, "x")).status_code == 403


@pytest.mark.tc("TC-B-194", "Off needs no biometric; scanner mode rejects phone punches")
@pytest.mark.regression
def test_off_and_scanner_modes(c):
    set_source(c, "off")
    h = login(c, "vp")
    assert c.post("/staff-attendance/check-in", headers=h, json=geo(c, h)).status_code == 200   # no signature needed
    set_source(c, "scanner")
    h2 = login(c, "coord")
    r = c.post("/staff-attendance/check-in", headers=h2, json=geo(c, h2))
    assert r.status_code == 400 and "station" in r.json()["detail"].lower()
    set_source(c, "off")   # leave the school as we found it for any later check


@pytest.mark.tc("TC-B-211", "With biometric switched off (production), the school counts as off and the endpoints are hidden")
@pytest.mark.regression
def test_switched_off(c, monkeypatch):
    set_source(c, "phone")                      # a school that chose phone mode while it was on
    h, _sk, dev_id = enrol(c, "T001")
    ph = login(c, "principal")
    monkeypatch.setenv("BIOMETRIC_ENABLED", "0")
    # the settings read still answers (older app builds hide their cards on 'off'), but says it's off
    assert c.get("/biometric/settings", headers=h).json() == {"source": "off", "enabled": False}
    s = c.get("/staff-attendance/settings", headers=ph).json()
    assert s["biometric_source"] == "off" and s["biometric_enabled"] is False
    # check-in needs no signature, although the school's stored source is still 'phone'
    assert c.post("/staff-attendance/check-in", headers=h, json=geo(c, h)).status_code == 200
    # every other biometric endpoint is gone
    for method, path in [("put", "/biometric/settings"), ("post", "/biometric/devices"), ("get", "/biometric/devices/me"),
                         ("post", "/biometric/challenge"), ("get", "/biometric/devices"),
                         ("post", f"/biometric/devices/{dev_id}/approve"), ("post", f"/biometric/devices/{dev_id}/revoke"),
                         ("get", "/biometric/stations"), ("post", "/biometric/stations"), ("post", "/biometric/stations/1/revoke"),
                         ("get", "/biometric/enrolments"), ("post", "/biometric/enrolments/1/remove")]:
        kw = {"json": {"source": "off"}} if path == "/biometric/settings" else {}
        assert getattr(c, method)(path, headers=ph, **kw).status_code == 404, path
    assert c.post("/biometric/station/scan", headers={"X-Station-Key": "x"}, json={"reference": "x"}).status_code == 404
    # switching it back on brings back the school's own choice and its approved device
    monkeypatch.setenv("BIOMETRIC_ENABLED", "1")
    assert c.get("/biometric/settings", headers=h).json() == {"source": "phone", "enabled": True}
    assert c.get("/biometric/devices/me", headers=h).json()["status"] == "active"
    # unset: on only for DEV/TEST servers
    monkeypatch.delenv("BIOMETRIC_ENABLED")
    monkeypatch.setenv("APP_ENV", "prod")
    assert c.get("/biometric/settings", headers=h).json()["enabled"] is False
    monkeypatch.setenv("APP_ENV", "test")
    assert c.get("/biometric/settings", headers=h).json()["enabled"] is True
    monkeypatch.setenv("BIOMETRIC_ENABLED", "1")
    set_source(c, "off")
