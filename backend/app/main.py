import hashlib
import json
import logging
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.gzip import DEFAULT_EXCLUDED_CONTENT_TYPES, GZipMiddleware
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from .migrate import migrate
from .routers import (academics, admin, appversion, auth, backups, bell, biometric, comms, dashboard, data, fees, leaves, media, notifications, onboarding, payroll, portal, public,
                      school, settings, staff_attendance, student_access, transport, uploads)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    migrate()
    from .reset import reset_if_asked
    reset_if_asked()               # DEV / TEST only, once per DATA_RESET id: a fresh start with new demo data
    from .auth import ensure_secret
    from .db import SessionLocal
    from .seed import ensure_platform, seed_demo_if_empty

    with SessionLocal() as db:
        ensure_secret(db)
        from datetime import timedelta

        from sqlalchemy import delete

        from .models import DataSnapshot, utcnow
        db.execute(delete(DataSnapshot).where(DataSnapshot.created_at < utcnow() - timedelta(days=30)))   # undo copies expire
        db.commit()

    ensure_platform()  # plans + super admin account
    if os.getenv("SEED_DEMO", "1") == "1":
        # demo data must never stop the server from starting
        from . import seed

        for fn in (seed.seed_demo_if_empty, seed.seed_phase2_demo, seed.seed_fees_demo, seed.seed_bell_demo, seed.seed_showcase_demo, seed.seed_payroll_demo, seed.seed_multichild_demo):
            try:
                fn()
            except Exception:  # noqa: BLE001
                logging.getLogger("seed").exception("%s failed — skipped", fn.__name__)
    yield


APP_ENV = os.getenv("APP_ENV", "prod")
# The interactive API reference is for DEV and TEST; the live API does not publish its own map.
_docs = APP_ENV != "prod" or os.getenv("API_DOCS") == "1"
app = FastAPI(title="Prangan API", version="0.6.0", lifespan=lifespan, docs_url="/docs" if _docs else None,
              redoc_url=None, openapi_url="/openapi.json" if _docs else None)

# Which websites may call this API from a browser (the Android app is not a browser and is unaffected).
# Each environment allows only ITS OWN portal site, plus the public Prangan website; localhost only outside PROD.
# If Render gives a portal site a different address, list it in CORS_ORIGINS (comma separated) on that API service.
_portal = {"prod": "https://prangan-portal.onrender.com", "test": "https://prangan-portal-test.onrender.com",
           "dev": "https://prangan-portal-dev.onrender.com"}.get(APP_ENV, "")
_origins = [o for o in [_portal, "https://javedrnc.github.io"] if o]
_origins += [o.strip().rstrip("/") for o in os.getenv("CORS_ORIGINS", "").split(",") if o.strip().startswith("https://") or APP_ENV != "prod" and o.strip()]
_origin_re = r"http://(localhost|127\.0\.0\.1)(:\d+)?" if APP_ENV != "prod" else None



PUBLIC_CACHEABLE = {"/", "/app/version", "/public/schools"}
MAX_JSON_BODY = 1024 * 1024              # 1 MB is far above any real form or list this API accepts
MAX_UPLOAD_BODY = 21 * 1024 * 1024       # the two Excel import routes (their own check is 20 MB)
MAX_IMAGE_BODY = 10 * 1024 * 1024 + 256 * 1024   # a photo of up to 10 MB (storage.MAX_UPLOAD) plus the form around it
MAX_PHOTOS_AT_ONCE = int(os.getenv("MAX_PHOTO_UPLOADS", "3"))   # more answer "try again in a moment" at once
PHOTO_IDLE_SECONDS = float(os.getenv("PHOTO_IDLE_SECONDS", "30"))     # an upload that sends nothing for this long gives up
PHOTO_SECONDS = float(os.getenv("PHOTO_UPLOAD_SECONDS", "600"))        # overall cap: 10 MB even at ~150 kbps fits in this


class BodyLimit:
    """Refuse oversized request bodies BEFORE they are read into memory or onto disk — this runs ahead of sign-in,
    so an anonymous caller can't exhaust the small server with one huge request."""

    def __init__(self, inner):
        self.inner = inner
        self.photos = 0
        self.uploading: set[str] = set()

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope["method"] in ("GET", "HEAD", "OPTIONS"):
            return await self.inner(scope, receive, send)
        path = scope["path"]
        photo = path == "/uploads/image"
        limit = MAX_UPLOAD_BODY if path.endswith("/data/import") else MAX_IMAGE_BODY if photo else MAX_JSON_BODY
        headers = dict(scope.get("headers") or [])
        declared = headers.get(b"content-length", b"")
        big_msg = "That photo is over 10 MB. Please choose a photo smaller than 10 MB." if photo else "That request is too large."
        too_big = JSONResponse({"detail": big_msg}, status_code=413)
        if photo:
            # Only a signed-in person's upload takes one of the few photo places (so nobody can hold them all with
            # anonymous slow connections), and an upload that hasn't finished sending in PHOTO_SECONDS gives its place up.
            auth_h = next((v for k, v in scope.get("headers") or [] if k == b"authorization"), b"")
            from .auth import genuine_token
            if auth_h[:7].lower() != b"bearer " or not genuine_token(auth_h[7:].decode("latin-1").strip()):
                return await JSONResponse({"detail": "Not logged in"}, status_code=401)(scope, receive, send)
            who = hashlib.sha256(auth_h[7:].strip()).hexdigest()          # the token itself, however the header is written
            if who in self.uploading:                                      # one at a time per session
                return await JSONResponse({"detail": "Your other photo is still uploading. Please wait for it to finish."},
                                          status_code=503, headers={"Retry-After": "5"})(scope, receive, send)
            if self.photos >= MAX_PHOTOS_AT_ONCE:                          # each holds up to 10 MB and needs the photo worker
                return await JSONResponse({"detail": "Many photos are being uploaded right now. Please try again in a moment."},
                                          status_code=503, headers={"Retry-After": "5"})(scope, receive, send)
            self.photos += 1
            self.uploading.add(who)
            try:
                return await self._limited(scope, receive, send, limit, declared, too_big, deadline=PHOTO_SECONDS)
            finally:
                self.photos -= 1
                self.uploading.discard(who)
        return await self._limited(scope, receive, send, limit, declared, too_big)

    async def _limited(self, scope, receive, send, limit, declared, too_big, deadline: float | None = None):
        if declared.isdigit() and int(declared) > limit:
            return await too_big(scope, receive, send)
        seen = 0
        import asyncio
        import time as _time
        ends = _time.monotonic() + deadline if deadline else None

        async def limited():
            nonlocal seen
            if ends is None:
                msg = await receive()
            else:                                       # the body must arrive within the deadline (no slow trickling)
                try:
                    msg = await asyncio.wait_for(receive(), max(0.1, min(PHOTO_IDLE_SECONDS, ends - _time.monotonic())))
                except TimeoutError:
                    raise _TooSlow from None
            if msg["type"] == "http.request":
                seen += len(msg.get("body") or b"")
                if seen > limit:
                    raise _TooLarge(json.loads(too_big.body)["detail"])
            return msg

        try:
            await self.inner(scope, limited, send)
        except _TooLarge:
            await too_big(scope, receive, send)
        except _TooSlow as e:
            await JSONResponse({"detail": e.detail}, status_code=408)(scope, receive, send)


class _TooLarge(StarletteHTTPException):
    """Raised while the body is read. An HTTPException, so FastAPI's form reader passes it on unchanged (it turns other
    errors into a vague 400)."""

    def __init__(self, detail: str = "That request is too large."):
        super().__init__(413, detail)


class _TooSlow(StarletteHTTPException):
    def __init__(self):
        super().__init__(408, "The photo is arriving too slowly. Please try again on a better connection.")


MAX_ACTIVE = int(os.getenv("MAX_ACTIVE_REQUESTS", "8"))     # requests worked on at once; the rest wait their turn
MAX_WAITING = int(os.getenv("MAX_WAITING_REQUESTS", "400"))  # beyond this the server says "busy" at once
MAX_WAIT_S = float(os.getenv("MAX_WAIT_SECONDS", "20"))      # a phone gives up after about 30 s: don't do work nobody waits for


class RequestGate:
    """Lets only MAX_ACTIVE requests into the API at a time; the others wait here, holding nothing.

    Without it a rush freezes the server: each request runs in steps (sign-in check, then the work, then the reply), every
    step needs one of the 40 worker threads, and the request keeps its database connection between steps. With more
    requests than connections, all 40 threads end up waiting for a connection while every connection belongs to a request
    waiting for a thread — nothing moves until the 30-second pool timeout, again and again (found by the 1500-person stress
    test). Here requests wait without a thread or a connection, so the ones inside always finish.
    MAX_ACTIVE must stay below the database pool (db.py), which leaves room for a second connection per request."""

    def __init__(self, inner):
        self.inner = inner
        self.sem = None
        self.waiting = 0

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope["path"] == "/" or scope["method"] == "OPTIONS":
            return await self.inner(scope, receive, send)       # the health check never queues
        import asyncio

        if self.sem is None:
            self.sem = asyncio.Semaphore(MAX_ACTIVE)
        busy = JSONResponse({"detail": "The server is busy right now. Please try again in a moment."}, status_code=503,
                            headers={"Retry-After": "5"})
        if self.waiting >= MAX_WAITING:
            return await busy(scope, receive, send)
        self.waiting += 1
        try:
            await asyncio.wait_for(self.sem.acquire(), MAX_WAIT_S)
        except TimeoutError:
            return await busy(scope, receive, send)
        finally:
            self.waiting -= 1
        try:
            await self.inner(scope, receive, send)
        finally:
            self.sem.release()


# Compress JSON/text replies (gzip) when the caller accepts it: lists of students, fees or marks shrink by 70-90%, which
# matters most on slow mobile data. Images (already compressed) and Excel files (already zip) are sent as they are.
# Safe with this API's sign-in: tokens travel in the Authorization header, never in cookies, so the BREACH attack
# (guessing secrets from compressed sizes of cross-site requests) has nothing to work with.
GZIP_MIN_BYTES = 1000
app.add_middleware(GZipMiddleware, minimum_size=GZIP_MIN_BYTES, compresslevel=5,
                   exclude_content_types=DEFAULT_EXCLUDED_CONTENT_TYPES + (
                       "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", "application/pdf"))
class SessionLimit:
    """Per-session request limit (auth.session_wait), checked before a request may queue in RequestGate, so one runaway
    session gets "wait a moment" at once instead of filling the queue for everyone. Sits inside CORS so a 429 still
    carries the CORS headers the portal needs to read it."""

    def __init__(self, inner):
        self.inner = inner

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http" and scope["method"] != "OPTIONS":
            # the FIRST Authorization header, the same one sign-in (HTTPBearer) reads: a second, junk header must not
            # be what gets counted while the first one signs the request in
            auth_h = next((v for k, v in scope.get("headers") or [] if k == b"authorization"), b"")
            if auth_h[:7].lower() == b"bearer ":
                from .auth import session_wait
                wait = session_wait(auth_h[7:].decode("latin-1").strip())
                if wait:
                    return await JSONResponse({"detail": "Too many requests from this device. Please wait a moment."}, status_code=429,
                                              headers={"Retry-After": str(int(wait + 0.999))})(scope, receive, send)
        return await self.inner(scope, receive, send)


app.add_middleware(RequestGate)
app.add_middleware(SessionLimit)
app.add_middleware(BodyLimit)
app.add_middleware(CORSMiddleware, allow_origins=_origins, allow_origin_regex=_origin_re, allow_credentials=False,
                   allow_methods=["GET", "POST", "PUT", "DELETE"], allow_headers=["Authorization", "Content-Type"],
                   expose_headers=["Content-Disposition"], max_age=600)




@app.exception_handler(RequestValidationError)
async def validation_error(_request, exc: RequestValidationError):
    """Say which field is wrong and why, without echoing back what was sent (it may hold a password or a huge body)."""
    return JSONResponse({"detail": [{"loc": list(e.get("loc", ())), "msg": str(e.get("msg", "Invalid value")), "type": e.get("type", "")}
                                    for e in exc.errors()[:20]]}, status_code=422)


@app.middleware("http")
async def security_headers(request, call_next):
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "no-referrer")
    response.headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
    if request.url.path not in PUBLIC_CACHEABLE:          # everything else may hold personal data
        response.headers.setdefault("Cache-Control", "no-store")
    return response


for r in (auth.router, school.router, academics.router, dashboard.router, settings.router, admin.router,
          leaves.router, comms.router, comms.poll_router, staff_attendance.router, biometric.router, biometric.station_router, transport.router, fees.router, bell.router, data.router, appversion.router, public.router, onboarding.router, portal.router, payroll.router, student_access.router, notifications.router, backups.router, media.router, uploads.router):
    app.include_router(r)


@app.get("/")
def health():
    # "commit" tells the QA run which build is live (Render sets RENDER_GIT_COMMIT)
    return {"ok": True, "app": "prangan-api", "version": app.version, "env": os.getenv("APP_ENV", "prod"),
            "commit": os.getenv("RENDER_GIT_COMMIT", "")[:12]}
