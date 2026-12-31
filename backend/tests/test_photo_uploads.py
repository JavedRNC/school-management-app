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
    orig = os.path.join(storage._LOCAL_DIR, "orig", base + ".jpg")
    assert os.path.isfile(orig) and open(orig, "rb").read() == data            # byte for byte as uploaded
    assert c.get(f"/media/orig/{base}.jpg").status_code == 404                 # never served (it may hold the camera's location)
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
    assert Image.open(io.BytesIO(out["main"][0])).size[1] > Image.open(io.BytesIO(out["main"][0])).size[0]
