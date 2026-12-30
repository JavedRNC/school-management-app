"""Biometric staff attendance (F56).

School-wide source (off | phone | scanner), set by the principal. In phone mode each staff member binds ONE device,
approved by the principal; at check-in/out the phone signs a short-lived single-use challenge with a key held in the
phone's secure hardware. Only the public key is stored server-side — a database leak cannot forge a punch. Scanner mode
(a shared station at the office) is Phase 2; this module reserves the setting and rejects phone punches meanwhile.
"""
import base64
import hashlib
import os
import secrets
from datetime import datetime, timedelta

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from cryptography.hazmat.primitives.serialization import load_der_public_key
from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..auth import audit, require, require_module
from ..db import get_db
from ..deps import get_prefs
from ..models import BiometricEnrolment, BiometricStation, Role, School, StaffAttendance, StaffDevice, User, utcnow
from ..util import SCHOOL_TZ, day_status, today


def biometric_enabled() -> bool:
    """Biometric attendance is switched off on production for now (Javed, 30 Dec): BIOMETRIC_ENABLED=1 turns it on,
    =0 off; unset means on for DEV/TEST (APP_ENV dev|test) and off everywhere else. While off, every school counts as
    source 'off', the settings read says so, and every other /biometric endpoint answers 404. Stored devices, stations
    and each school's chosen source are kept untouched, so switching it back on restores them."""
    v = os.getenv("BIOMETRIC_ENABLED")
    if v is not None:
        return v == "1"
    return os.getenv("APP_ENV", "prod") in ("dev", "test")


def _feature_on() -> None:
    if not biometric_enabled():
        raise HTTPException(404, "Not Found")


router = APIRouter(prefix="/biometric", tags=["biometric"], dependencies=[Depends(require_module("staff_attendance"))])

STAFF = (Role.teacher, Role.vice_principal, Role.coordinator)
MANAGER = (Role.principal,)   # the principal manages this for their school; the platform admin uses /admin/*, not school-scoped prefs
CHALLENGE_TTL = timedelta(seconds=120)


def _mock_ok() -> bool:
    """Dev/QA only (never set in prod, like ALLOW_DEFAULT_ADMIN_PASSWORD): lets a build with no hardware signing send
    signature="MOCK" so the flow can be exercised by hand. Automated tests sign for real and never rely on this."""
    return os.getenv("BIOMETRIC_MOCK", "0") == "1"


def _pub_ok(public_key: str, key_alg: str) -> bool:
    try:
        raw = base64.b64decode(public_key, validate=True)
        if key_alg == "ed25519":
            Ed25519PublicKey.from_public_bytes(raw)
        else:
            load_der_public_key(raw)
        return True
    except Exception:  # noqa: BLE001
        return False


def verify_sig(dev: StaffDevice, challenge_hex: str, signature_b64: str) -> bool:
    """True iff signature_b64 is dev's signature over the challenge bytes. Never raises — any error means 'not valid'."""
    try:
        sig = base64.b64decode(signature_b64, validate=True)
        pub = base64.b64decode(dev.public_key, validate=True)
        msg = challenge_hex.encode()
        if dev.key_alg == "ed25519":
            Ed25519PublicKey.from_public_bytes(pub).verify(sig, msg)
        elif dev.key_alg == "ecdsa-p256":
            load_der_public_key(pub).verify(sig, msg, ec.ECDSA(hashes.SHA256()))
        else:
            return False
        return True
    except Exception:  # noqa: BLE001
        return False


def _active(db: Session, user_id: int) -> StaffDevice | None:
    return db.scalar(select(StaffDevice).where(StaffDevice.user_id == user_id, StaffDevice.status == "active"))


def require_biometric(db: Session, user: User, signature: str | None) -> StaffDevice | None:
    """Enforce the school's biometric source at check-in/out. Returns the device used (phone mode) or None (off).
    Consumes the device's challenge (single-use) whatever the outcome, so a signature can't be replayed."""
    src = (get_prefs(db, user.school_id).biometric_source or "off") if biometric_enabled() else "off"
    if src == "off":
        return None
    if src == "scanner":
        raise HTTPException(400, "This school records attendance at the biometric station in the office.")
    dev = _active(db, user.id)
    if not dev:
        raise HTTPException(403, "Set up biometric attendance on your phone and ask your principal to approve it first.")
    if _mock_ok() and signature == "MOCK":
        dev.challenge = dev.challenge_at = None
        dev.last_used_at = utcnow()
        db.commit()
        return dev
    if not signature:
        raise HTTPException(400, "Biometric confirmation is required to mark attendance.")
    fresh = bool(dev.challenge and dev.challenge_at and utcnow() - dev.challenge_at <= CHALLENGE_TTL)
    challenge = dev.challenge or ""
    dev.challenge = dev.challenge_at = None            # single-use: burn it and COMMIT now, so a later failure in this
    db.commit()                                        # request (e.g. geofence) can't roll the burn back and let it replay
    if not fresh:
        raise HTTPException(400, "Biometric check expired — please try again.")
    if not verify_sig(dev, challenge, signature):
        raise HTTPException(403, "Biometric verification failed. Use your registered phone and try again.")
    dev.last_used_at = utcnow()
    db.commit()
    return dev


def _out(d: StaffDevice, *, staff: str = "") -> dict:
    r = {"id": d.id, "label": d.label, "platform": d.platform, "status": d.status, "key_alg": d.key_alg,
         "created_at": d.created_at, "approved_at": d.approved_at, "last_used_at": d.last_used_at}
    if staff:
        r["user_id"], r["staff"] = d.user_id, staff
    return r


# ---------------- school setting (principal) ----------------
class SourceIn(BaseModel):
    source: str = Field(pattern=r"^(off|phone|scanner)$")


@router.get("/settings")
def get_settings(user: User = Depends(require(*STAFF, *MANAGER)), db: Session = Depends(get_db)):
    # Answered even while the feature is off, so older app builds read 'off' and hide their biometric cards.
    if not biometric_enabled():
        return {"source": "off", "enabled": False}
    return {"source": get_prefs(db, user.school_id).biometric_source or "off", "enabled": True}


@router.put("/settings", dependencies=[Depends(_feature_on)])
def set_settings(body: SourceIn, user: User = Depends(require(*MANAGER)), db: Session = Depends(get_db)):
    p = get_prefs(db, user.school_id)
    p.biometric_source = body.source
    audit(db, user, "biometric.source_set", body.source)
    db.commit()
    return {"source": p.biometric_source}


# ---------------- device registration (staff) ----------------
class DeviceIn(BaseModel):
    label: str = Field(default="", max_length=80)
    platform: str = Field(default="", max_length=20)
    public_key: str = Field(min_length=1, max_length=2000)
    key_alg: str = Field(default="ed25519", pattern=r"^(ed25519|ecdsa-p256)$")


@router.post("/devices", dependencies=[Depends(_feature_on)])
def register_device(body: DeviceIn, user: User = Depends(require(*STAFF)), db: Session = Depends(get_db)):
    if not _pub_ok(body.public_key, body.key_alg):
        raise HTTPException(400, "The device key is not valid.")
    if _active(db, user.id):
        raise HTTPException(409, "You already have an approved device. Ask your principal to remove it before registering a new one.")
    dev = db.scalar(select(StaffDevice).where(StaffDevice.user_id == user.id, StaffDevice.status == "pending"))
    if not dev:
        dev = StaffDevice(school_id=user.school_id, user_id=user.id)
        db.add(dev)
    dev.label, dev.platform, dev.public_key, dev.key_alg = body.label, body.platform, body.public_key, body.key_alg
    dev.status, dev.challenge, dev.challenge_at = "pending", None, None
    audit(db, user, "biometric.device_registered", dev.label or dev.platform)
    db.commit()
    return _out(dev)


@router.get("/devices/me", dependencies=[Depends(_feature_on)])
def my_device(user: User = Depends(require(*STAFF)), db: Session = Depends(get_db)):
    d = db.scalar(select(StaffDevice).where(StaffDevice.user_id == user.id, StaffDevice.status != "revoked").order_by(StaffDevice.id.desc()))
    return _out(d) if d else {"status": "none"}


@router.post("/challenge", dependencies=[Depends(_feature_on)])
def new_challenge(user: User = Depends(require(*STAFF)), db: Session = Depends(get_db)):
    dev = _active(db, user.id)
    if not dev:
        raise HTTPException(403, "No approved device yet. Ask your principal to approve your device first.")
    dev.challenge, dev.challenge_at = secrets.token_hex(32), utcnow()
    db.commit()
    return {"challenge": dev.challenge, "expires_in": int(CHALLENGE_TTL.total_seconds())}


# ---------------- device management (principal) ----------------
@router.get("/devices", dependencies=[Depends(_feature_on)])
def list_devices(user: User = Depends(require(*MANAGER)), db: Session = Depends(get_db)):
    rows = db.scalars(select(StaffDevice).where(StaffDevice.school_id == user.school_id, StaffDevice.status != "revoked")
                      .order_by(StaffDevice.status, StaffDevice.id)).all()
    names = {u.id: u.name for u in db.scalars(select(User).where(User.id.in_([r.user_id for r in rows] or [0])))}
    return [_out(r, staff=names.get(r.user_id, "")) for r in rows]


@router.post("/devices/{device_id}/approve", dependencies=[Depends(_feature_on)])
def approve_device(device_id: int, user: User = Depends(require(*MANAGER)), db: Session = Depends(get_db)):
    dev = db.get(StaffDevice, device_id)
    if not dev or dev.school_id != user.school_id:
        raise HTTPException(404, "Device not found")
    if dev.status == "active":
        return _out(dev)
    if dev.status != "pending":
        raise HTTPException(400, "This device can't be approved.")
    if _active(db, dev.user_id):
        raise HTTPException(409, "This staff member already has an approved device — remove it first.")
    dev.status, dev.approved_by, dev.approved_at = "active", user.id, utcnow()
    audit(db, user, "biometric.device_approved", f"user {dev.user_id} device {dev.id}")
    db.commit()
    return _out(dev)


@router.post("/devices/{device_id}/revoke", dependencies=[Depends(_feature_on)])
def revoke_device(device_id: int, user: User = Depends(require(*MANAGER)), db: Session = Depends(get_db)):
    dev = db.get(StaffDevice, device_id)
    if not dev or dev.school_id != user.school_id:
        raise HTTPException(404, "Device not found")
    dev.status, dev.challenge, dev.challenge_at = "revoked", None, None
    audit(db, user, "biometric.device_revoked", f"user {dev.user_id} device {dev.id}")
    db.commit()
    return {"ok": True}


# ================================================================ Phase 2: shared office scanner station
def _key_hash(key: str) -> str:
    return hashlib.sha256(key.encode()).hexdigest()


def station_auth(x_station_key: str | None = Header(default=None), db: Session = Depends(get_db)) -> BiometricStation:
    """Authenticate a station client by its key (never a user token). The key is matched by its SHA-256 hash."""
    if not x_station_key:
        raise HTTPException(401, "Station key required")
    st = db.scalar(select(BiometricStation).where(BiometricStation.key_hash == _key_hash(x_station_key), BiometricStation.active.is_(True)))
    if not st:
        raise HTTPException(401, "Invalid or disabled station key")
    st.last_seen_at = utcnow()
    db.commit()
    return st


def _mark_from_station(db: Session, school: School, user: User) -> dict:
    """Record a check-in (or, if already in, a check-out) for a staff member identified at the station. No geofence —
    the station itself is the proof of presence at school."""
    t = today()
    ok, reason = day_status(db, school, t)
    if not ok:
        raise HTTPException(400, f"No school today ({reason})")
    rec = db.scalar(select(StaffAttendance).where(StaffAttendance.user_id == user.id, StaffAttendance.date == t))
    if not rec:
        rec = StaffAttendance(school_id=school.id, user_id=user.id, date=t)
        db.add(rec)
    now_local = datetime.now(SCHOOL_TZ)
    if not rec.check_in_at:
        hh, mm = map(int, (get_prefs(db, school.id).late_after or "09:00").split(":"))
        rec.check_in_at, rec.late = utcnow(), (now_local.hour, now_local.minute) > (hh, mm)
        action = "in"
    elif not rec.check_out_at:
        rec.check_out_at = utcnow()
        action = "out"
    else:
        raise HTTPException(409, "Already checked in and out today")
    return {"action": action, "name": user.name, "late": rec.late}


# ---------------- station management (principal) ----------------
class StationIn(BaseModel):
    label: str = Field(default="", max_length=80)


def _station_out(s: BiometricStation) -> dict:
    return {"id": s.id, "label": s.label, "active": s.active, "created_at": s.created_at, "last_seen_at": s.last_seen_at}


@router.get("/stations", dependencies=[Depends(_feature_on)])
def list_stations(user: User = Depends(require(*MANAGER)), db: Session = Depends(get_db)):
    rows = db.scalars(select(BiometricStation).where(BiometricStation.school_id == user.school_id, BiometricStation.active.is_(True)).order_by(BiometricStation.id)).all()
    return [_station_out(s) for s in rows]


@router.post("/stations", dependencies=[Depends(_feature_on)])
def create_station(body: StationIn, user: User = Depends(require(*MANAGER)), db: Session = Depends(get_db)):
    key = secrets.token_urlsafe(32)
    st = BiometricStation(school_id=user.school_id, label=body.label.strip(), key_hash=_key_hash(key), created_by=user.id)
    db.add(st)
    audit(db, user, "biometric.station_created", body.label)
    db.commit()
    return {**_station_out(st), "key": key}        # the key is shown once and never stored in the clear


@router.post("/stations/{station_id}/revoke", dependencies=[Depends(_feature_on)])
def revoke_station(station_id: int, user: User = Depends(require(*MANAGER)), db: Session = Depends(get_db)):
    st = db.get(BiometricStation, station_id)
    if not st or st.school_id != user.school_id:
        raise HTTPException(404, "Station not found")
    st.active = False
    audit(db, user, "biometric.station_revoked", str(station_id))
    db.commit()
    return {"ok": True}


# ---------------- enrolment list / removal (principal) ----------------
@router.get("/enrolments", dependencies=[Depends(_feature_on)])
def list_enrolments(user: User = Depends(require(*MANAGER)), db: Session = Depends(get_db)):
    rows = db.scalars(select(BiometricEnrolment).where(BiometricEnrolment.school_id == user.school_id, BiometricEnrolment.status == "active").order_by(BiometricEnrolment.id)).all()
    names = {u.id: u.name for u in db.scalars(select(User).where(User.id.in_([r.user_id for r in rows] or [0])))}
    return [{"user_id": r.user_id, "staff": names.get(r.user_id, ""), "created_at": r.created_at, "last_used_at": r.last_used_at} for r in rows]


@router.post("/enrolments/{user_id}/remove", dependencies=[Depends(_feature_on)])
def remove_enrolment(user_id: int, user: User = Depends(require(*MANAGER)), db: Session = Depends(get_db)):
    enr = db.scalar(select(BiometricEnrolment).where(BiometricEnrolment.school_id == user.school_id, BiometricEnrolment.user_id == user_id, BiometricEnrolment.status == "active"))
    if not enr:
        raise HTTPException(404, "Not enrolled")
    enr.status = "removed"
    audit(db, user, "biometric.enrolment_removed", f"user {user_id}")
    db.commit()
    return {"ok": True}


# ---------------- station client endpoints (station-key auth, no user token) ----------------
station_router = APIRouter(prefix="/biometric/station", tags=["biometric"], dependencies=[Depends(_feature_on)])


class StationEnrolIn(BaseModel):
    user_id: int
    reference: str = Field(min_length=1, max_length=128)   # vendor template id captured at the station


class StationScanIn(BaseModel):
    reference: str = Field(min_length=1, max_length=128)


@station_router.post("/enrol")
def station_enrol(body: StationEnrolIn, st: BiometricStation = Depends(station_auth), db: Session = Depends(get_db)):
    u = db.get(User, body.user_id)
    if not u or u.school_id != st.school_id or u.role not in STAFF:
        raise HTTPException(404, "Staff member not found at this school")
    enr = db.scalar(select(BiometricEnrolment).where(BiometricEnrolment.school_id == st.school_id, BiometricEnrolment.user_id == u.id))
    if not enr:
        enr = BiometricEnrolment(school_id=st.school_id, user_id=u.id)
        db.add(enr)
    enr.reference, enr.status, enr.enrolled_by = body.reference, "active", st.id
    db.commit()
    return {"user_id": u.id, "staff": u.name, "status": "active"}


@station_router.post("/scan")
def station_scan(body: StationScanIn, st: BiometricStation = Depends(station_auth), db: Session = Depends(get_db)):
    if (get_prefs(db, st.school_id).biometric_source or "off") != "scanner":
        raise HTTPException(400, "This school is not set to use a biometric station.")
    enr = db.scalar(select(BiometricEnrolment).where(BiometricEnrolment.school_id == st.school_id, BiometricEnrolment.reference == body.reference, BiometricEnrolment.status == "active"))
    if not enr:
        raise HTTPException(404, "Fingerprint not recognised — enrol this staff member first.")
    u = db.get(User, enr.user_id)
    if not u or not u.active:
        raise HTTPException(404, "Staff member not found")
    res = _mark_from_station(db, db.get(School, st.school_id), u)
    enr.last_used_at = utcnow()
    db.commit()
    return res
