"""Speed and safety fixes from the Dec-31 review of common app mistakes: gzip-compressed replies, a request limit per
signed-in session (never per account, so several people can share one account), a time limit on Web Push sends, and
lists that load in one query instead of one query per row."""
import gzip
import os
import tempfile
import threading

if "DATABASE_URL" not in os.environ:
    os.environ["DATABASE_URL"] = f"sqlite:///{tempfile.NamedTemporaryFile(suffix='.db', delete=False).name}"
os.environ["SEED_DEMO"] = "1"
os.environ.setdefault("MEDIA_DIR", tempfile.mkdtemp(prefix="media-"))

import httpx  # noqa: E402
import requests  # noqa: E402
import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app import auth, ratelimit  # noqa: E402
from app.main import app  # noqa: E402


@pytest.fixture(scope="module")
def c():
    from sqlalchemy import MetaData

    from app.db import engine
    md = MetaData()
    md.reflect(bind=engine)
    md.drop_all(bind=engine)
    with TestClient(app) as client:
        yield client


def token(c, lid="principal", pw="demo123", code="DEMO01"):
    r = c.post("/auth/login", json={"school_code": code, "login_id": lid, "password": pw})
    assert r.status_code == 200, r.text
    return r.json()["token"]


def H(t):
    return {"Authorization": f"Bearer {t}"}


def raw_get(c, path, headers):
    """GET without letting the client unpack gzip, so the test sees exactly what the server sent."""
    with c.stream("GET", path, headers=headers) as r:
        return r.status_code, r.headers, b"".join(r.iter_raw())


# ---------------------------------------------------------------- compression
@pytest.mark.tc("TC-B-215", "JSON replies are gzip-compressed when the app accepts it; images and tiny replies are not")
@pytest.mark.sanity
@pytest.mark.regression
def test_gzip(c):
    h = H(token(c))
    status, headers, body = raw_get(c, "/users", {**h, "Accept-Encoding": "gzip"})
    assert status == 200 and headers.get("content-encoding") == "gzip"
    plain = c.get("/users", headers={**h, "Accept-Encoding": "identity"})
    assert "content-encoding" not in plain.headers
    unpacked = gzip.decompress(body)
    assert unpacked == plain.content                                       # same data, just smaller on the wire
    assert len(body) < len(unpacked) * 0.4, (len(body), len(unpacked))     # a list shrinks a lot
    assert headers.get("cache-control") == "no-store"                     # personal data still never cached
    # the health check is tiny: below the threshold it's sent as is
    s2, h2, _ = raw_get(c, "/", {"Accept-Encoding": "gzip"})
    assert s2 == 200 and "content-encoding" not in h2
    # an image is already compressed: it's sent as is
    url = c.post("/uploads/image", headers=h, data={"kind": "gallery"},
                 files={"file": ("p.jpg", _jpeg(), "image/jpeg")}).json()["url"]
    s3, h3, img = raw_get(c, url, {"Accept-Encoding": "gzip"})
    assert s3 == 200 and "content-encoding" not in h3 and h3["content-type"] == "image/webp" and img[8:12] == b"WEBP"


def _jpeg():
    import io

    from PIL import Image
    b = io.BytesIO()
    Image.new("RGB", (1600, 1200), (30, 120, 60)).save(b, "JPEG", quality=95)
    return b.getvalue()


# ---------------------------------------------------------------- per-session limit, shared accounts
@pytest.mark.tc("TC-B-216", "Three people sharing one principal account each get their own session and allowance")
@pytest.mark.sanity
@pytest.mark.regression
def test_shared_account_sessions(c, monkeypatch):
    sessions = [token(c) for _ in range(3)]                    # three phones, one principal account, signed in together
    assert len(set(sessions)) == 3                             # distinct sessions even when signed in in the same second
    errors = []

    def work(t):
        for path in ("/auth/me", "/classes", "/users", "/dashboard", "/school/me") * 4:
            r = c.get(path, headers=H(t))
            if r.status_code != 200:
                errors.append((path, r.status_code))
    threads = [threading.Thread(target=work, args=(t,)) for t in sessions]
    for th in threads:
        th.start()
    for th in threads:
        th.join()
    assert not errors, errors                                  # all three work at once: nobody is blocked or signed out
    # signing in on a 4th device does not end the others
    token(c)
    assert all(c.get("/auth/me", headers=H(t)).status_code == 200 for t in sessions)


@pytest.mark.tc("TC-B-217", "A session over its request limit is asked to wait (429), others on the same account carry on, and nobody is signed out")
@pytest.mark.regression
def test_session_limit(c, monkeypatch):
    clock = {"now": 1000.0}
    from types import SimpleNamespace
    monkeypatch.setattr(ratelimit, "time", SimpleNamespace(monotonic=lambda: clock["now"]))      # only the limiter's clock
    monkeypatch.setattr(auth, "SESSION_LIMIT_PER_MIN", 5)
    a, b = token(c), token(c)
    for _ in range(5):
        assert c.get("/auth/me", headers=H(a)).status_code == 200
    clock["now"] += 20
    over = c.get("/auth/me", headers=H(a))
    assert over.status_code == 429 and over.headers.get("retry-after") == "40"     # the rest of this minute
    assert "wait" in over.json()["detail"].lower()
    assert c.get("/auth/me", headers=H(b)).status_code == 200       # the same account on another phone is not affected
    clock["now"] += 41                                               # the minute passes
    assert c.get("/auth/me", headers=H(a)).status_code == 200       # the same session works again: it was never ended
    # junk and expired tokens are not counted (current_user refuses them as before), so they can't fill the table
    before = len(ratelimit._windows)
    for i in range(30):
        assert c.get("/auth/me", headers=H(f"junk.{i}.token")).status_code == 401
    assert len(ratelimit._windows) == before
    # a second, junk Authorization header can't hide the real session from the count
    for _ in range(5):
        c.get("/auth/me", headers=H(a))
    sneaky = c.get("/auth/me", headers=httpx.Headers([("Authorization", f"Bearer {a}"), ("Authorization", "Bearer junk")]))
    assert sneaky.status_code == 429, sneaky.status_code
    # the normal limit is far above real use
    monkeypatch.setattr(auth, "SESSION_LIMIT_PER_MIN", 600)
    assert all(c.get("/classes", headers=H(a)).status_code == 200 for _ in range(150))
    # SESSION_LIMIT_PER_MIN=0 turns it off
    monkeypatch.setattr(auth, "SESSION_LIMIT_PER_MIN", 0)
    assert all(c.get("/auth/me", headers=H(a)).status_code == 200 for _ in range(20))


@pytest.mark.tc("TC-B-221", "Two sign-ins to one account in the same second still get two separate sessions")
@pytest.mark.regression
def test_same_second_sessions_differ(c, monkeypatch):
    import datetime as real_dt
    fixed = real_dt.datetime(2026, 12, 31, 10, 0, 0, tzinfo=real_dt.timezone.utc)

    class Frozen(real_dt.datetime):
        @classmethod
        def now(cls, tz=None):
            return fixed
    monkeypatch.setattr(auth, "datetime", Frozen)
    t1, t2 = token(c), token(c)
    assert t1 != t2
    monkeypatch.setattr(auth, "SESSION_LIMIT_PER_MIN", 3)
    for _ in range(3):
        assert c.get("/auth/me", headers=H(t1)).status_code == 200
    assert c.get("/auth/me", headers=H(t1)).status_code == 429
    assert c.get("/auth/me", headers=H(t2)).status_code == 200      # its own allowance


@pytest.mark.tc("TC-B-218", "The session counter keeps two numbers per session, and the table never grows without bound")
@pytest.mark.regression
def test_window_counter_memory(monkeypatch):
    monkeypatch.setattr(ratelimit, "MAX_KEYS", 50)
    for i in range(200):
        assert ratelimit.window_wait(f"session:{i}", 10, 60) == 0
    assert len(ratelimit._windows) <= 51
    assert all(len(w) == 2 for w in ratelimit._windows.values())


# ---------------------------------------------------------------- web push time limit
@pytest.mark.tc("TC-B-219", "A Web Push send has a time limit, so a push service that hangs can't hold the sender")
@pytest.mark.regression
def test_webpush_timeout(c, monkeypatch):
    import pywebpush

    from app import webpush
    from app.db import SessionLocal
    from app.models import User, WebPushSubscription
    monkeypatch.setenv("VAPID_PRIVATE_KEY", "test-key")
    monkeypatch.setenv("VAPID_SUBJECT", "mailto:test@example.com")
    with SessionLocal() as db:
        uid = db.query(User).filter(User.login_id == "principal").first().id
        db.add(WebPushSubscription(user_id=uid, endpoint="https://push.example/abc", p256dh="k", auth="a"))
        db.commit()
    seen = {}

    def fake(**kw):
        seen.update(kw)
        raise requests.exceptions.ReadTimeout("push service did not answer")
    monkeypatch.setattr(pywebpush, "webpush", fake)
    webpush.deliver([uid], "Test", "Body", {})                    # a hanging service is logged, not raised
    assert seen.get("timeout") == webpush.PUSH_TIMEOUT_S == 10
    with SessionLocal() as db:                                     # the subscription is kept (only 404/410 remove it)
        assert db.query(WebPushSubscription).filter(WebPushSubscription.user_id == uid).count() == 1


# ---------------------------------------------------------------- one query, not one per row
@pytest.mark.tc("TC-B-220", "Matching a new school against existing ones by name + PIN uses one query")
@pytest.mark.regression
def test_existing_school_by_pin_one_query(c):
    from sqlalchemy import event

    from app.db import SessionLocal, engine
    from app.models import School, SchoolDetails
    from app.routers.onboarding import existing_school
    with SessionLocal() as db:
        schools = db.query(School).all()
        for s in schools:
            d = db.get(SchoolDetails, s.id) or SchoolDetails(school_id=s.id)
            d.pin = "834001"
            db.add(d)
        db.commit()
        target = schools[0]
        count = {"n": 0}

        def on(*_a):
            count["n"] += 1
        event.listen(engine, "before_cursor_execute", on)
        try:
            found = existing_school(db, "", f"  {target.name.upper()} ", "834001")
            missing = existing_school(db, "", "No Such School", "834001")
        finally:
            event.remove(engine, "before_cursor_execute", on)
        assert found is not None and found.id == target.id and missing is None
        assert count["n"] == 2, count                               # one query per lookup, however many schools share the PIN
