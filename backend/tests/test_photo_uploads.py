"""Photo uploads up to 10 MB (Jan 2027): phone photos of any normal size go through; the photo is kept as taken
(private) and the app gets a sharp copy sized for the screen; banners get a "whole photo" and a "fill" version; very
large or many-at-once uploads can't exhaust the small server."""
import io
import os
import tempfile

if "DATABASE_URL" not in os.environ:
    os.environ["DATABASE_URL"] = f"sqlite:///{tempfile.NamedTemporaryFile(suffix='.db', delete=False).name}"
os.environ["SEED_DEMO"] = "1"
os.environ.setdefault("MEDIA_DIR", tempfile.mkdtemp(prefix="media-"))

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from PIL import Image  # noqa: E402

from app import storage  # noqa: E402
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


def H(c):
    r = c.post("/auth/login", json={"school_code": "DEMO01", "login_id": "principal", "password": "demo123"})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}


def photo_of(mb: float) -> bytes:
    """A real JPEG of about `mb` megabytes (camera-like noise doesn't compress, so the size is predictable)."""
    px = int(mb * 1024 * 1024 / 1.03)
    w = int((px * 4 / 3) ** 0.5)
    h = px // w
    b = io.BytesIO()
    Image.frombytes("RGB", (w, h), os.urandom(w * h * 3)).save(b, "JPEG", quality=93)
    return b.getvalue()


def up(c, h, data, kind="banner", name="p.jpg", ct="image/jpeg"):
    return c.post("/uploads/image", headers=h, data={"kind": kind}, files={"file": (name, data, ct)})


@pytest.mark.tc("TC-B-222", "Phone photos of 2, 5 and 9 MB upload; one over 10 MB is refused with a clear message")
@pytest.mark.sanity
@pytest.mark.regression
def test_sizes(c):
    h = H(c)
    for mb in (2, 5, 9):
        data = photo_of(mb)
        assert 0.8 * mb * 1048576 < len(data) < 10 * 1048576, len(data)
        r = up(c, h, data)
        assert r.status_code == 200, (mb, r.status_code, r.text[:200])
        assert r.json()["url"].endswith(".webp") and r.json()["width"] > 1000
    big = photo_of(10.6)
    assert len(big) > storage.MAX_UPLOAD
    r = up(c, h, big)
    assert r.status_code == 413 and "smaller than 10 MB" in r.json()["detail"]
    # the same when the size isn't announced up front (sent in chunks)
    def chunks():
        yield b"--b\r\nContent-Disposition: form-data; name=\"file\"; filename=\"p.jpg\"\r\nContent-Type: image/jpeg\r\n\r\n"
        for _ in range(11):
            yield b"\0" * (1024 * 1024)
    r = c.post("/uploads/image", headers={**h, "Content-Type": "multipart/form-data; boundary=b"}, content=chunks())
    assert r.status_code == 413 and "smaller than 10 MB" in r.json()["detail"], (r.status_code, r.text[:200])
    # every other API keeps its 1 MB limit
    r = c.post("/posts", headers={**h, "Content-Type": "application/json"}, content=b'{"title": "' + b"x" * (1100 * 1024) + b'"}')
    assert r.status_code == 413 and r.json()["detail"] == "That request is too large."


@pytest.mark.tc("TC-B-223", "The photo as taken is kept privately at full quality; only the screen copy is served")
@pytest.mark.regression
def test_original_kept_private(c):
    h = H(c)
    data = photo_of(2)
    r = up(c, h, data, kind="gallery").json()
    base = r["url"].removeprefix("/media/").rsplit(".", 1)[0]
    orig = os.path.join(storage._ORIG_DIR, base + ".jpg")
    assert os.path.isfile(orig) and open(orig, "rb").read() == data            # byte for byte as uploaded
    assert not os.path.exists(os.path.join(storage._LOCAL_DIR, base + ".jpg"))  # outside what /media serves
    # never served (it may hold the camera's location), whatever path tricks are tried
    rel = os.path.relpath(storage._ORIG_DIR, storage._LOCAL_DIR)
    for path in (f"/media/orig/{base}.jpg", f"/media/./{base}.jpg", f"/media/{rel}/{base}.jpg", f"/media//{base}.webp",
                 f"/media/./orig/{base}.jpg", f"/media/%2e%2e/{os.path.basename(storage._ORIG_DIR)}/{base}.jpg"):
        assert c.get(path).status_code == 404, path
    assert storage.get(f"../{os.path.basename(storage._ORIG_DIR)}/{base}.jpg") is None
    assert storage.get(f"./{base}.webp") is None and storage.get(f"{base}.webp") is not None
    # an early test build kept originals under media/orig/: those are never served either
    os.makedirs(os.path.join(storage._LOCAL_DIR, "orig"), exist_ok=True)
    with open(os.path.join(storage._LOCAL_DIR, "orig", f"{base}.jpg"), "wb") as f:
        f.write(data)
    for path in (f"/media/orig/{base}.jpg", f"/media/ORIG/{base}.jpg"):
        assert c.get(path).status_code == 404, path
    shown = Image.open(io.BytesIO(c.get(r["url"]).content))
    assert shown.format == "WEBP" and max(shown.size) <= 2048 and len(c.get(r["url"]).content) < len(data)


@pytest.mark.tc("TC-B-224", "A banner gets a whole-photo version (soft blurred edges, nothing cut) and a fill version")
@pytest.mark.sanity
@pytest.mark.regression
def test_banner_fit_and_fill(c):
    h = H(c)
    b = io.BytesIO()
    Image.new("RGB", (1000, 1000), (220, 20, 20)).save(b, "PNG")            # a square photo for a 12:5 banner
    r = up(c, h, b.getvalue(), name="sq.png", ct="image/png").json()
    assert r["url"].endswith(".webp") and r["fill_url"].endswith("_fill.webp") and (r["width"], r["height"]) == (1000, 1000)
    fit = Image.open(io.BytesIO(c.get(r["url"]).content)).convert("RGB")
    fill = Image.open(io.BytesIO(c.get(r["fill_url"]).content)).convert("RGB")
    assert fit.size == fill.size == (2400, 1000)
    red = lambda px: px[0] > 180 and px[1] < 60 and px[2] < 60                 # noqa: E731
    assert red(fit.getpixel((1200, 500))) and red(fit.getpixel((710, 30)))     # the whole square is there, centred
    assert not red(fit.getpixel((40, 500)))                                    # the sides are the darker blurred fill
    assert red(fill.getpixel((40, 500))) and red(fill.getpixel((2360, 980)))   # fill: the photo covers everything
    hint = c.get("/uploads/hint?kind=banner", headers=h).json()
    assert (hint["width"], hint["height"], hint["fit"], hint["min_width"], hint["max_bytes"]) == (2400, 1000, "banner", 1200, 10 * 1024 * 1024)
    assert c.get("/uploads/hint?kind=avatar", headers=h).json()["fit"] == "cover"


@pytest.mark.tc("TC-B-225", "A photo with too many pixels is refused before it fills memory, and photos are processed a few at a time")
@pytest.mark.regression
def test_memory_guards(c, monkeypatch):
    h = H(c)
    b = io.BytesIO()
    Image.new("1", (8000, 8000)).save(b, "PNG")                                  # 64 MP, but a tiny file
    r = up(c, h, b.getvalue(), name="huge.png", ct="image/png")
    assert r.status_code == 400 and "60 megapixels" in r.json()["detail"]
    b = io.BytesIO()
    Image.new("1", (5000, 5000)).save(b, "PNG")                                  # 25 MP PNG: can't be decoded at a reduced scale
    r = up(c, h, b.getvalue(), name="big.png", ct="image/png")
    assert r.status_code == 400 and "save it as JPEG" in r.json()["detail"]
    big_jpeg = io.BytesIO()
    Image.new("RGB", (6000, 6000), (10, 90, 160)).save(big_jpeg, "JPEG", quality=90)   # a 36 MP JPEG is fine: decoded small
    assert up(c, h, big_jpeg.getvalue(), kind="gallery").status_code == 200
    import threading
    monkeypatch.setattr(storage, "_WORKERS", threading.BoundedSemaphore(1))
    monkeypatch.setattr(storage, "WAIT_SECONDS", 0.2)
    assert storage._WORKERS.acquire()                                            # someone else is busy with a photo
    try:
        r = up(c, h, photo_of(0.3))
        assert r.status_code == 503 and r.headers.get("retry-after") == "5"
    finally:
        storage._WORKERS.release()
    assert up(c, h, photo_of(0.3)).status_code == 200                           # and goes through once it's free


@pytest.mark.tc("TC-B-227", "Only a few photo uploads are let in at once; the rest are asked to try again straight away")
@pytest.mark.regression
def test_photo_gate(c, monkeypatch):
    from app import main
    h = H(c)
    gate = next(m for m in _middlewares(app) if isinstance(m, main.BodyLimit))
    monkeypatch.setattr(gate, "photos", main.MAX_PHOTOS_AT_ONCE)                 # as if 3 uploads were already in progress
    r = up(c, h, photo_of(0.3))
    assert r.status_code == 503 and r.headers.get("retry-after") == "5"
    assert c.get("/auth/me", headers=h).status_code == 200                       # the rest of the API carries on
    monkeypatch.setattr(gate, "photos", 0)
    assert up(c, h, photo_of(0.3)).status_code == 200
    # a photo place is only for a signed-in person: anonymous or made-up tokens are turned away first
    assert c.post("/uploads/image", data={"kind": "banner"}, files={"file": ("p.jpg", photo_of(0.1), "image/jpeg")}).status_code == 401
    bad = {"Authorization": "Bearer made.up.token"}
    assert c.post("/uploads/image", headers=bad, data={"kind": "banner"}, files={"file": ("p.jpg", photo_of(0.1), "image/jpeg")}).status_code == 401
    assert gate.photos == 0


def _middlewares(asgi):
    seen, node = [], asgi.middleware_stack
    while node is not None and len(seen) < 30:
        seen.append(node)
        node = getattr(node, "app", None) or getattr(node, "inner", None)
    return seen


@pytest.mark.tc("TC-B-228", "An upload that stops sending gives its photo place up (408); a session uploads one photo at a time")
@pytest.mark.regression
def test_slow_upload_frees_its_place(c, monkeypatch):
    import asyncio

    from app import main
    h = H(c)
    gate = next(m for m in _middlewares(app) if isinstance(m, main.BodyLimit))
    monkeypatch.setattr(main, "PHOTO_IDLE_SECONDS", 0.3)
    boundary = "xyz"
    first = (f"--{boundary}\r\nContent-Disposition: form-data; name=\"kind\"\r\n\r\nbanner\r\n"
             f"--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"p.jpg\"\r\nContent-Type: image/jpeg\r\n\r\n").encode()
    sent = []

    async def run():
        msgs = [{"type": "http.request", "body": first, "more_body": True}]

        async def receive():
            if msgs:
                return msgs.pop(0)
            await asyncio.sleep(3600)                                           # the phone stops sending

        async def send(m):
            sent.append(m)
        scope = {"type": "http", "asgi": {"version": "3.0"}, "http_version": "1.1", "method": "POST", "scheme": "http",
                 "path": "/uploads/image", "raw_path": b"/uploads/image", "query_string": b"", "root_path": "",
                 "server": ("test", 80), "client": ("127.0.0.1", 5000),
                 "headers": [(b"authorization", h["Authorization"].encode()), (b"host", b"test"),
                             (b"content-type", f"multipart/form-data; boundary={boundary}".encode())]}
        await app(scope, receive, send)
    asyncio.run(run())
    start = next(m for m in sent if m["type"] == "http.response.start")
    body = b"".join(m.get("body", b"") for m in sent if m["type"] == "http.response.body")
    assert start["status"] == 408 and b"too slowly" in body, (start, body)
    assert gate.photos == 0 and not gate.uploading                              # the place is free again
    # one photo at a time per session: a second upload from the same session while one is in progress waits its turn
    import hashlib
    token = h["Authorization"].split(" ", 1)[1]
    gate.uploading.add(hashlib.sha256(token.encode()).hexdigest())
    try:
        r = up(c, h, photo_of(0.2))
        assert r.status_code == 503 and "other photo is still uploading" in r.json()["detail"]
        assert up(c, {"Authorization": f"bearer   {token}"}, photo_of(0.2)).status_code == 503     # same token, written differently
        assert up(c, H(c), photo_of(0.2)).status_code == 200                     # another session (same account) is fine
    finally:
        gate.uploading.clear()


@pytest.mark.tc("TC-B-226", "A phone photo taken sideways is turned upright")
@pytest.mark.regression
def test_rotation_respected(c):
    im = Image.new("RGB", (1600, 800), (20, 120, 200))
    exif = Image.Exif()
    exif[0x0112] = 6                                                              # "rotate 90°": the camera was held upright
    b = io.BytesIO()
    im.save(b, "JPEG", exif=exif)
    out = storage.process_all(b.getvalue(), "gallery")
    assert out["size"] == (800, 1600)
    big = io.BytesIO()
    Image.new("RGB", (6000, 4000), (20, 120, 200)).save(big, "JPEG", exif=exif)   # large: decoded at a reduced scale
    assert storage.process_all(big.getvalue(), "avatar")["size"] == (4000, 6000)    # still reports the size as taken
    tif = io.BytesIO()
    Image.new("RGB", (100, 100)).save(tif, "TIFF")
    with pytest.raises(ValueError):
        storage.process_all(tif.getvalue(), "gallery")                               # only JPEG, PNG, WebP and GIF
    assert Image.open(io.BytesIO(out["main"][0])).size[1] > Image.open(io.BytesIO(out["main"][0])).size[0]
