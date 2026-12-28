"""Image uploads + storage (F15 foundation): server-side resize/compress keeps images tiny, /uploads stores them and
/media serves them, and banners accept an uploaded image. Uses the local-folder storage fallback (no R2 in CI)."""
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


def _img(w=3000, h=2000, fmt="JPEG"):
    b = io.BytesIO()
    Image.new("RGB", (w, h), (12, 90, 200)).save(b, fmt, quality=95)
    return b.getvalue()


@pytest.fixture(scope="module")
def c():
    from sqlalchemy import MetaData

    from app.db import engine
    md = MetaData()
    md.reflect(bind=engine)
    md.drop_all(bind=engine)
    with TestClient(app) as client:
        yield client


def login(c, lid, pw="demo123", code="DEMO01"):
    r = c.post("/auth/login", json={"school_code": code, "login_id": lid, "password": pw})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}


@pytest.mark.tc("TC-B-199", "Uploads are resized small and auto-fitted to each kind's size")
@pytest.mark.regression
def test_resize(c):
    raw = _img()
    small, ext, ct = storage.process(raw, "banner")
    assert Image.open(io.BytesIO(small)).size == (1200, 400) and ext == "jpg"
    assert len(small) < len(raw) and len(small) < 60_000          # much smaller than the original
    assert Image.open(io.BytesIO(storage.process(raw, "avatar")[0])).size == (320, 320)
    with pytest.raises(ValueError):
        storage.process(b"not an image", "banner")


@pytest.mark.tc("TC-B-200", "Upload stores a resized image and /media serves it with a long cache")
@pytest.mark.regression
def test_upload_and_serve(c):
    h = login(c, "principal")
    assert c.get("/uploads/hint?kind=banner", headers=h).json()["recommended"]
    r = c.post("/uploads/image", headers=h, data={"kind": "banner"}, files={"file": ("p.jpg", _img(), "image/jpeg")})
    assert r.status_code == 200
    url = r.json()["url"]
    assert url.startswith("/media/DEMO01_banner_") and url.count("/") == 2        # one flat segment under /media/
    g = c.get(url)
    assert g.status_code == 200 and g.headers["content-type"] == "image/jpeg"
    assert "immutable" in g.headers.get("cache-control", "") and len(g.content) < 60_000
    assert c.get("/media/DEMO01/banner/nope.jpg").status_code == 404
    # a non-image is rejected
    bad = c.post("/uploads/image", headers=h, data={"kind": "banner"}, files={"file": ("x.txt", b"hello", "text/plain")})
    assert bad.status_code == 400


@pytest.mark.tc("TC-B-201", "A banner accepts an uploaded /media image, not just an https link")
@pytest.mark.regression
def test_banner_accepts_uploaded_image(c):
    h = login(c, "principal")
    url = c.post("/uploads/image", headers=h, data={"kind": "banner"}, files={"file": ("p.jpg", _img(), "image/jpeg")}).json()["url"]
    r = c.post("/banners", headers=h, json={"title": "Sports Day", "image_url": url})
    assert r.status_code == 200, r.text
    assert r.json()["image_url"] == url
    # a non-image, non-https string is still refused
    bad = c.post("/banners", headers=h, json={"title": "x", "image_url": "javascript:alert(1)"})
    assert bad.status_code == 400


@pytest.mark.tc("TC-B-202", "A school logo is uploaded and saved on the school; junk is refused")
@pytest.mark.regression
def test_school_logo(c):
    h = login(c, "principal")
    url = c.post("/uploads/image", headers=h, data={"kind": "logo"}, files={"file": ("l.png", _img(600, 600, "PNG"), "image/png")}).json()["url"]
    assert c.put("/school/settings", headers=h, json={"logo_url": url}).status_code == 200
    assert c.get("/school/me", headers=h).json()["logo_url"] == url
    assert c.put("/school/settings", headers=h, json={"logo_url": "ftp://x/y.png"}).status_code == 422
    assert c.put("/school/settings", headers=h, json={"logo_url": ""}).status_code == 200        # clearing is allowed


@pytest.mark.tc("TC-B-203", "A staff member's profile photo is uploaded and saved on the user")
@pytest.mark.regression
def test_profile_photo(c):
    h = login(c, "principal")
    teacher = next(u for u in c.get("/users", headers=h).json() if u["role"] == "teacher")
    url = c.post("/uploads/image", headers=h, data={"kind": "avatar"}, files={"file": ("a.jpg", _img(500, 500), "image/jpeg")}).json()["url"]
    assert c.put(f"/users/{teacher['id']}", headers=h, json={"photo_url": url}).status_code == 200
    assert next(u for u in c.get("/users", headers=h).json() if u["id"] == teacher["id"])["photo_url"] == url
    assert c.put(f"/users/{teacher['id']}", headers=h, json={"photo_url": "data:x"}).status_code == 422
