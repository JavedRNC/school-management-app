"""Biometric staff attendance (F56).

School-wide source (off | phone | scanner), set by the principal. In phone mode each staff member binds ONE device,
approved by the principal; at check-in/out the phone signs a short-lived single-use challenge with a key held in the
phone's secure hardware. Only the public key is stored server-side — a database leak cannot forge a punch. Scanner mode
(a shared station at the office) is Phase 2; this module reserves the setting and rejects phone punches meanwhile.
"""
import base64
import os
import secrets
from datetime import timedelta

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from cryptography.hazmat.primitives.serialization import load_der_public_key
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..auth import audit, require, require_module
from ..db import get_db
from ..deps import get_prefs
from ..models import Role, StaffDevice, User, utcnow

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
    src = get_prefs(db, user.school_id).biometric_source or "off"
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
    return {"source": get_prefs(db, user.school_id).biometric_source or "off"}


@router.put("/settings")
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


@router.post("/devices")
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


@router.get("/devices/me")
def my_device(user: User = Depends(require(*STAFF)), db: Session = Depends(get_db)):
    d = db.scalar(select(StaffDevice).where(StaffDevice.user_id == user.id, StaffDevice.status != "revoked").order_by(StaffDevice.id.desc()))
    return _out(d) if d else {"status": "none"}


@router.post("/challenge")
def new_challenge(user: User = Depends(require(*STAFF)), db: Session = Depends(get_db)):
    dev = _active(db, user.id)
    if not dev:
        raise HTTPException(403, "No approved device yet. Ask your principal to approve your device first.")
    dev.challenge, dev.challenge_at = secrets.token_hex(32), utcnow()
    db.commit()
    return {"challenge": dev.challenge, "expires_in": int(CHALLENGE_TTL.total_seconds())}


# ---------------- device management (principal) ----------------
@router.get("/devices")
def list_devices(user: User = Depends(require(*MANAGER)), db: Session = Depends(get_db)):
    rows = db.scalars(select(StaffDevice).where(StaffDevice.school_id == user.school_id, StaffDevice.status != "revoked")
                      .order_by(StaffDevice.status, StaffDevice.id)).all()
    names = {u.id: u.name for u in db.scalars(select(User).where(User.id.in_([r.user_id for r in rows] or [0])))}
    return [_out(r, staff=names.get(r.user_id, "")) for r in rows]


@router.post("/devices/{device_id}/approve")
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


@router.post("/devices/{device_id}/revoke")
def revoke_device(device_id: int, user: User = Depends(require(*MANAGER)), db: Session = Depends(get_db)):
    dev = db.get(StaffDevice, device_id)
    if not dev or dev.school_id != user.school_id:
        raise HTTPException(404, "Device not found")
    dev.status, dev.challenge, dev.challenge_at = "revoked", None, None
    audit(db, user, "biometric.device_revoked", f"user {dev.user_id} device {dev.id}")
    db.commit()
    return {"ok": True}
