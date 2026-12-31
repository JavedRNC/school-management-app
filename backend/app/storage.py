"""Image storage for schools (banners, avatars, logos, ID-card photos, gallery, check-in selfies).

Every upload is auto-oriented, resized and compressed with Pillow BEFORE it is stored, so both the stored object and
what the app downloads stay small — the phone never pulls a multi-megabyte camera image. The storage backend is
Cloudflare R2 when it is configured (the same credentials the daily backup already uses) and a local folder otherwise
(dev/CI), so this needs no new configuration. Images are served through the API's /media/{key} route, so the bucket
never has to be made public. Keys are random and content is immutable, so /media can be cached forever.
"""
import io
import os
import secrets
from datetime import date

from PIL import Image, ImageOps

# kind -> (max_w, max_h, fit). fit="cover" crops to fill the box exactly; fit="contain" keeps the whole image within it.
SPECS: dict[str, tuple[int, int, str]] = {
    "banner": (1200, 400, "cover"),
    "avatar": (320, 320, "cover"),
    "logo": (400, 400, "contain"),
    "gallery": (1280, 1280, "contain"),
    "idphoto": (480, 600, "cover"),
    "selfie": (480, 480, "cover"),
}

# A short, human hint shown in the UI next to the file picker so people upload something that fits well.
RECOMMENDED: dict[str, str] = {
    "banner": "Wide image, about 1200×400 px (3:1). Anything you upload is auto-fitted to this size.",
    "avatar": "A square photo, at least 320×320 px. It's cropped to a square automatically.",
    "logo": "A square logo (PNG with transparent background works best), at least 400×400 px.",
    "gallery": "Landscape photos look best, at least 1280 px wide.",
    "idphoto": "A portrait photo, at least 480×600 px. It's cropped to fit the ID card.",
    "selfie": "A clear selfie; it's squared automatically.",
}

MAX_UPLOAD = 10 * 1024 * 1024          # reject a raw upload larger than this (before resizing)
_LOCAL_DIR = os.getenv("MEDIA_DIR", "/tmp/prangan-media")


def recommended(kind: str) -> str:
    return RECOMMENDED.get(kind, RECOMMENDED["gallery"])


def process(data: bytes, kind: str) -> tuple[bytes, str, str]:
    """Auto-orient, resize and compress. Returns (bytes, ext, content_type). Raises ValueError on an invalid image."""
    w, h, fit = SPECS.get(kind, SPECS["gallery"])
    try:
        im = Image.open(io.BytesIO(data))
        im = ImageOps.exif_transpose(im)        # respect the phone camera's rotation
    except Exception as e:  # noqa: BLE001
        raise ValueError("That file isn't a valid image.") from e
    # WebP: about 25-35% smaller than the same picture as JPEG/PNG at the same look, and shown natively by Android, the
    # app's web build and every current browser. Logos keep their transparency and sharp edges (lossless WebP, still
    # smaller than PNG); everything else is lossy WebP. Images stored earlier as .jpg/.png keep working unchanged.
    if kind == "logo" and im.mode in ("RGBA", "LA", "P"):
        im = im.convert("RGBA")
        im.thumbnail((w, h), Image.LANCZOS)
        buf = io.BytesIO()
        im.save(buf, "WEBP", lossless=True, method=4)
        return buf.getvalue(), "webp", "image/webp"
    im = im.convert("RGB")
    if fit == "cover":
        im = ImageOps.fit(im, (w, h), Image.LANCZOS)     # crop to fill the box exactly (auto-fit)
    else:
        im.thumbnail((w, h), Image.LANCZOS)              # shrink to fit within the box, keep aspect
    buf = io.BytesIO()
    im.save(buf, "WEBP", quality=80, method=4)
    return buf.getvalue(), "webp", "image/webp"


_TYPES = {".png": "image/png", ".webp": "image/webp", ".jpg": "image/jpeg", ".jpeg": "image/jpeg"}


def _r2():
    from .r2backup import _client, is_configured
    if is_configured():
        return _client(), os.getenv("R2_BUCKET")
    return None, None


def _put(key: str, data: bytes, content_type: str) -> None:
    client, bucket = _r2()
    if client:
        client.put_object(Bucket=bucket, Key=f"media/{key}", Body=data, ContentType=content_type)
        return
    path = os.path.join(_LOCAL_DIR, key)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(data)


def get(key: str) -> tuple[bytes, str] | None:
    """Fetch stored bytes + content-type for /media serving, or None if missing."""
    if ".." in key or key.startswith("/"):
        return None
    client, bucket = _r2()
    if client:
        try:
            o = client.get_object(Bucket=bucket, Key=f"media/{key}")
            return o["Body"].read(), o.get("ContentType", "application/octet-stream")
        except Exception:  # noqa: BLE001
            return None
    path = os.path.join(_LOCAL_DIR, key)
    if not os.path.isfile(path):
        return None
    with open(path, "rb") as f:
        return f.read(), _TYPES.get(os.path.splitext(key)[1].lower(), "image/jpeg")


def store_image(school_code: str, kind: str, data: bytes) -> str:
    """Resize+store an uploaded image and return the /media path to save on the record."""
    if not data:
        raise ValueError("No image was uploaded.")
    if len(data) > MAX_UPLOAD:
        raise ValueError("Image is too large — please use one under 10 MB.")
    small, ext, ct = process(data, kind)
    # One flat path segment (so /media/{key} is a single segment): the school code stays as a prefix for lifecycle/clean-up.
    key = f"{school_code}_{kind}_{date.today():%Y%m}_{secrets.token_hex(8)}.{ext}"
    _put(key, small, ct)
    return f"/media/{key}"
