import hashlib
import logging
import os
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from .db import get_db
from .models import AuditLog, Role, School, User
from .perms import RANK, level_of
from .subscription import can_write, school_modules

DEV_SECRET = "dev-only-secret-change-me-in-production-0123456789"
_ENV_SECRET = os.getenv("JWT_SECRET", "")
# Fail closed: no usable secret until ensure_secret() runs at startup (a weak/public JWT_SECRET is ignored).
SECRET: str | None = _ENV_SECRET if len(_ENV_SECRET) >= 32 and _ENV_SECRET != DEV_SECRET else None


def secret() -> str:
    if not SECRET:
        raise RuntimeError("Server secret not initialised")
    return SECRET


def derived_key(purpose: str) -> bytes:
    """Separate keys per use (JWT, backup signature, backup vault) from one server secret."""
    import hashlib
    import hmac as _h

    return _h.new(secret().encode(), purpose.encode(), hashlib.sha256).digest()


def ensure_secret(db) -> None:
    """Use JWT_SECRET (≥32 chars) when set; otherwise a random secret kept in the database — never a public default."""
    global SECRET
    if SECRET:
        return
    if _ENV_SECRET:
        logging.getLogger("auth").warning("JWT_SECRET is too short or the public default — using a generated secret instead")
    import secrets as _s

    from .models import Meta
    row = db.get(Meta, "jwt_secret")
    if not row:
        row = Meta(key="jwt_secret", value=_s.token_urlsafe(48))
        db.add(row)
        db.commit()
    SECRET = row.value


TOKEN_DAYS = 7
MAX_FAILED = 5            # wrong passwords from ONE network address before that address must wait
ACCOUNT_MAX_FAILED = 25   # wrong passwords from anywhere before the account itself is locked for a while
LOCK_MINUTES = 15
bearer = HTTPBearer(auto_error=False)


def hash_password(pw: str) -> str:
    return bcrypt.hashpw(pw.encode(), bcrypt.gensalt()).decode()


def verify_password(pw: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(pw.encode(), hashed.encode())
    except ValueError:
        return False


STAFF_MIN_PASSWORD = 8      # passwords people choose for themselves (staff and admin); students and parents: 6
MIN_PASSWORD = 6            # also the minimum for temporary passwords, which must be changed at first sign-in


def check_password_rules(pw: str, login_id: str, minimum: int = MIN_PASSWORD) -> None:
    if len(pw) < minimum:
        raise HTTPException(400, f"Password must be at least {minimum} characters")
    if len(pw.encode()) > 72:                      # bcrypt's limit — longer input would be cut off or rejected
        raise HTTPException(400, "Password is too long (use up to 72 letters; fewer for non-English letters)")
    if pw.strip().lower() == (login_id or "").strip().lower():
        raise HTTPException(400, "Password can't be the same as the login ID")


WEB_TOKEN_HOURS = 12
WEB_ROLES = {"admin", "principal"}


def pw_stamp(user: User) -> str:
    """Changes whenever the password does; lets a web session end when the password is changed."""
    import hashlib
    return hashlib.sha256((user.password_hash or "").encode()).hexdigest()[:12]


def make_token(user: User, web: bool = False) -> str:
    """Every token carries a stamp of the password, so ALL of a user's sessions end when the password is changed or reset.
    The platform admin always gets a short session; portal (web) sessions are short for everyone."""
    short = web or user.role.value == "admin"
    exp = datetime.now(timezone.utc) + (timedelta(hours=WEB_TOKEN_HOURS) if short else timedelta(days=TOKEN_DAYS))
    # jti: a random id, so two sign-ins in the same second (two people sharing an account) still get different sessions
    claims = {"sub": str(user.id), "role": user.role.value, "sid": user.school_id, "pw": pw_stamp(user), "exp": exp,
              "jti": os.urandom(8).hex()}
    if web:
        claims["web"] = True
    return jwt.encode(claims, secret(), algorithm="HS256")


def audit(db: Session, actor: User | None, action: str, detail: str = "", school_id: int | None = None) -> None:
    db.add(AuditLog(school_id=school_id if school_id is not None else (actor.school_id if actor else None),
                    actor_id=actor.id if actor else None, actor_name=actor.name if actor else "system",
                    actor_role=actor.role.value if actor else "", action=action, detail=detail[:2000]))


def _show(v) -> str:
    if v is None or v == "":
        return "—"
    if hasattr(v, "isoformat"):
        v = v.isoformat()
    s = str(v)
    return s if len(s) <= 60 else s[:57] + "…"


def snap(obj, fields) -> dict:
    """The current values of some fields, to compare after a change (see changes())."""
    return {f: getattr(obj, f, None) for f in fields}


def changes(before: dict, after: dict | object, labels: dict | None = None) -> str:
    """'Name: Asha → Asha K; Phone: — → 98…' for the fields whose value changed. `after` may be the object itself."""
    out = []
    for k, old in before.items():
        new = after.get(k) if isinstance(after, dict) else getattr(after, k, None)
        if _show(old) != _show(new):
            out.append(f"{(labels or {}).get(k, k.replace('_', ' '))}: {_show(old)} → {_show(new)}")
    return "; ".join(out)


# Requests one signed-in SESSION (one login on one phone or browser) may make per minute. Counted per session, never per
# account: several people sharing one principal account each have their own session and their own allowance, and
# going over only answers "wait a moment" (429) — it never signs anyone out. Far above real use (a busy screen makes a
# few requests); it stops one runaway script or stolen token from hogging the small server. Enforced by
# main.SessionLimit before a request may queue for the server, so a flood can't crowd everyone else out.
SESSION_LIMIT_PER_MIN = int(os.getenv("SESSION_LIMIT_PER_MIN", "600"))


def genuine_token(token: str) -> bool:
    """A signed, unexpired token (who it belongs to is checked later, by current_user)."""
    if not SECRET:
        return False
    try:
        jwt.decode(token, SECRET, algorithms=["HS256"])
        return True
    except jwt.PyJWTError:
        return False


def session_wait(token: str) -> float:
    """0 when this session may go ahead; otherwise the seconds to wait. Only a genuine (signed, unexpired) token is
    counted, so made-up tokens can't fill the counter table — they are refused by current_user as usual."""
    if SESSION_LIMIT_PER_MIN <= 0 or not SECRET:
        return 0.0
    try:
        jwt.decode(token, SECRET, algorithms=["HS256"])
    except jwt.PyJWTError:
        return 0.0
    from . import ratelimit
    return ratelimit.window_wait("session:" + hashlib.sha256(token.encode()).hexdigest()[:32], SESSION_LIMIT_PER_MIN, 60)


ALLOW_DURING_PW_CHANGE ={"/auth/me", "/auth/password", "/auth/consent", "/school/me"}


def current_user(request: Request, creds: HTTPAuthorizationCredentials | None = Depends(bearer),
                 db: Session = Depends(get_db)) -> User:
    if not creds:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Not logged in")
    try:
        data = jwt.decode(creds.credentials, secret(), algorithms=["HS256"])
    except jwt.PyJWTError:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Session expired — please sign in again")
    user = db.get(User, int(data["sub"]))
    if not user or not user.active:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Account not found or removed")
    if data.get("pw") != pw_stamp(user) or (data.get("web") and user.role.value not in WEB_ROLES):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Session expired — please sign in again")
    request.state.web = bool(data.get("web"))
    if user.school_id:
        school = db.get(School, user.school_id)
        if not school or school.suspended:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "This school's account is suspended. Please contact support.")
        if request.method != "GET" and request.url.path not in ALLOW_DURING_PW_CHANGE and not can_write(school):
            raise HTTPException(status.HTTP_402_PAYMENT_REQUIRED, "Subscription expired — the app is read-only until it's renewed.")
    if user.must_change_password and request.url.path not in ALLOW_DURING_PW_CHANGE:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "PASSWORD_CHANGE_REQUIRED")
    return user


def require(*roles: Role):
    def dep(user: User = Depends(current_user)) -> User:
        if user.role not in roles:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Not allowed for your role")
        return user

    return dep


def require_area(area: str, level: str = "view"):
    """Principal: always. VP/Coordinator: per their permissions."""
    def dep(user: User = Depends(current_user)) -> User:
        if RANK[level_of(user, area)] < RANK[level]:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "You don't have permission for this")
        return user

    return dep


def require_module(module: str):
    def dep(user: User = Depends(current_user), db: Session = Depends(get_db)) -> User:
        if user.school_id:
            s = db.get(School, user.school_id)
            if module not in school_modules(db, s):
                raise HTTPException(status.HTTP_403_FORBIDDEN, f"MODULE_NOT_ENABLED:{module}")
        return user

    return dep


admin_only = require(Role.admin)
school_user = require(Role.principal, Role.vice_principal, Role.coordinator, Role.accountant, Role.teacher, Role.student, Role.parent)
staff = require(Role.principal, Role.vice_principal, Role.coordinator, Role.teacher)
managers = require(Role.principal, Role.vice_principal, Role.coordinator)
student_only = require(Role.student)
