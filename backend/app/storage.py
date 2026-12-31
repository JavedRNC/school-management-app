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
import threading
from datetime import date

from PIL import Image, ImageFilter, ImageOps, JpegImagePlugin

# kind -> (width, height, fit) of the copy the app shows. Sizes are twice the on-screen size so photos stay sharp on
# today's phone screens. fit: "cover" fills the box exactly (edges may be cut); "contain" keeps the whole picture
# inside the box; "banner" makes two copies: the whole photo over a soft blurred fill of itself ("fit", nothing is
# cut) and a filled one ("fill", edges cut). The school picks one in the banner preview.
SPECS: dict[str, tuple[int, int, str]] = {
    "banner": (2400, 1000, "banner"),      # 12:5 — the shape of the banner card in the app
    "avatar": (640, 640, "cover"),
    "logo": (800, 800, "contain"),
    "gallery": (2048, 2048, "contain"),
    "idphoto": (960, 1200, "cover"),
    "selfie": (960, 960, "cover"),
}

# A short, human hint shown in the UI next to the file picker so people upload something that fits well.
RECOMMENDED: dict[str, str] = {
    "banner": "Wide photo, about 2400×1000 px (12:5). Up to 10 MB. You'll see a preview before it goes live.",
    "avatar": "A square photo, at least 640×640 px. Up to 10 MB. It's cropped to a square.",
    "logo": "A square logo (PNG with transparent background works best), at least 800×800 px. Up to 10 MB.",
    "gallery": "Landscape photos look best, at least 2048 px wide. Up to 10 MB.",
    "idphoto": "A portrait photo, at least 960×1200 px. Up to 10 MB. It's cropped to fit the ID card.",
    "selfie": "A clear selfie; it's squared automatically. Up to 10 MB.",
}

MAX_UPLOAD = 10 * 1024 * 1024          # the largest photo accepted, as uploaded (the app and portal check it first too)
MAX_PIXELS = 60_000_000                # 60 megapixels: far above any phone camera; stops "image bombs" filling memory
TOO_BIG = "That photo is over 10 MB. Please choose a photo smaller than 10 MB."
_LOCAL_DIR = os.getenv("MEDIA_DIR", "/tmp/prangan-media")
# Photos as taken live OUTSIDE what /media can reach: their own R2 prefix and their own local folder.
_ORIG_DIR = os.getenv("ORIGINALS_DIR", _LOCAL_DIR.rstrip("/") + "-originals")
MAX_OTHER_PIXELS = 20_000_000          # PNG/WebP/GIF can't be decoded at a reduced scale, so they get a lower cap (20 MP)
FORMATS = ["JPEG", "PNG", "WEBP", "GIF"]       # JPEG includes MPO (opened through the JPEG reader)
Image.init()
# At most this many photos are decoded and resized at once: a 10 MB phone photo needs ~100 MB of memory while it is
# worked on, and the server is small. Others wait a few seconds, then are asked to try again (main.BodyLimit also lets
# only a few uploads in at once, so waiting photos never crowd out the rest of the API).
_WORKERS = threading.BoundedSemaphore(int(os.getenv("IMAGE_WORKERS", "1")))
WAIT_SECONDS = 8


class Busy(Exception):
    """Too many photos are being processed right now."""


def recommended(kind: str) -> str:
    return RECOMMENDED.get(kind, RECOMMENDED["gallery"])


def spec(kind: str) -> dict:
    """What the clients need to warn before uploading: the box, how it is filled, and the smallest size that looks
    sharp (half the stored size, i.e. the on-screen size)."""
    w, h, fit = SPECS.get(kind, SPECS["gallery"])
    return {"width": w, "height": h, "fit": fit, "min_width": w // 2, "min_height": h // 2, "max_bytes": MAX_UPLOAD}


def _open(data: bytes, box: tuple[int, int]) -> Image.Image:
    try:
        im = Image.open(io.BytesIO(data), formats=FORMATS)
        w, h = im.size
    except Exception as e:  # noqa: BLE001
        raise ValueError("That file isn't a valid image.") from e
    too_many = "That photo has too many pixels (over 60 megapixels). Please use a smaller one."
    if w * h > MAX_PIXELS:
        raise ValueError(too_many)
    jpeg = isinstance(im, JpegImagePlugin.JpegImageFile)    # includes MPO, the JPEG many phones write
    if not jpeg and w * h > MAX_OTHER_PIXELS:
        raise ValueError("That photo has too many pixels for a PNG or WebP (over 20 megapixels). Please save it as JPEG or use a smaller one.")
    try:
        turned = im.getexif().get(0x0112, 1) in (5, 6, 7, 8)
    except Exception:  # noqa: BLE001
        turned = False
    im.info["taken_size"] = (h, w) if turned else (w, h)      # as taken (upright), before any reduced-scale decoding
    try:
        if jpeg:
            side = max(box)
            im.draft("RGB", (side, side))              # decode at a reduced scale: far less memory, same result
        im.load()
        ImageOps.exif_transpose(im, in_place=True)     # respect the phone camera's rotation, without another copy
    except Exception as e:  # noqa: BLE001
        raise ValueError("That file isn't a valid image.") from e
    return im


def _webp(im: Image.Image, lossless: bool = False) -> bytes:
    buf = io.BytesIO()
    if lossless:
        im.save(buf, "WEBP", lossless=True, method=4)
    else:
        im.save(buf, "WEBP", quality=90, method=4)
    return buf.getvalue()


def _contain(im: Image.Image, box: tuple[int, int]) -> Image.Image:
    """Scale (up or down) so the whole picture fits inside the box."""
    w, h = im.size
    s = min(box[0] / w, box[1] / h)
    return im.resize((max(1, round(w * s)), max(1, round(h * s))), Image.LANCZOS)


def _fit_on_blur(im: Image.Image, box: tuple[int, int]) -> Image.Image:
    """The whole photo, centred, over a soft blurred copy of itself that fills the rest of the box — nothing is cut."""
    bw, bh = box
    small = ImageOps.fit(im, (max(1, bw // 10), max(1, bh // 10)), Image.BILINEAR)
    bg = small.filter(ImageFilter.GaussianBlur(4)).resize(box, Image.BILINEAR)
    bg = Image.blend(bg, Image.new("RGB", box, (0, 0, 0)), 0.18)      # a little darker, so the photo stands out
    fg = _contain(im, box)
    bg.paste(fg, ((bw - fg.width) // 2, (bh - fg.height) // 2))
    return bg


def process_all(data: bytes, kind: str) -> dict:
    """Auto-orient and size the copies the app shows. Returns {"main": (bytes, ext, content_type), "fill": ... (banners
    only), "size": (w, h) of the photo as taken}. Raises ValueError for an invalid image, Busy when the server is
    already working on as many photos as it safely can."""
    w, h, fit = SPECS.get(kind, SPECS["gallery"])
    if not _WORKERS.acquire(timeout=WAIT_SECONDS):
        raise Busy()
    try:
        im = _open(data, (w, h))
        size = im.info.get("taken_size", im.size)
        # Logos keep transparency and sharp edges: lossless WebP (still smaller than PNG).
        if kind == "logo" and im.mode in ("RGBA", "LA", "P"):
            im = im.convert("RGBA")
            im.thumbnail((w, h), Image.LANCZOS)
            return {"main": (_webp(im, lossless=True), "webp", "image/webp"), "size": size}
        if im.mode != "RGB":
            im = im.convert("RGB")
        if fit == "banner":
            return {"main": (_webp(_fit_on_blur(im, (w, h))), "webp", "image/webp"),
                    "fill": (_webp(ImageOps.fit(im, (w, h), Image.LANCZOS)), "webp", "image/webp"), "size": size}
        if fit == "cover":
            out = ImageOps.fit(im, (w, h), Image.LANCZOS)            # fill the box exactly (edges may be cut)
        else:
            out = im
            out.thumbnail((w, h), Image.LANCZOS)                     # shrink to fit within the box, keep aspect (in place)
        return {"main": (_webp(out), "webp", "image/webp"), "size": size}
    finally:
        _WORKERS.release()


def process(data: bytes, kind: str) -> tuple[bytes, str, str]:
    """The main copy only: (bytes, ext, content_type)."""
    return process_all(data, kind)["main"]


_TYPES = {".png": "image/png", ".webp": "image/webp", ".jpg": "image/jpeg", ".jpeg": "image/jpeg"}
_ORIGINAL_EXT = {"JPEG": "jpg", "MPO": "jpg", "PNG": "png", "WEBP": "webp", "GIF": "gif", "BMP": "bmp", "TIFF": "tif"}


def _r2():
    from .r2backup import _client, is_configured
    if is_configured():
        return _client(), os.getenv("R2_BUCKET")
    return None, None


def _put(key: str, data: bytes, content_type: str, private: bool = False) -> None:
    """Store under media/ (served by /media) or, private=True, under originals/ (never served)."""
    client, bucket = _r2()
    if client:
        client.put_object(Bucket=bucket, Key=f"{'originals' if private else 'media'}/{key}", Body=data, ContentType=content_type)
        return
    path = os.path.join(_ORIG_DIR if private else _LOCAL_DIR, key)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(data)


def get(key: str) -> tuple[bytes, str] | None:
    """Fetch stored bytes + content-type for /media serving, or None if missing."""
    parts = key.split("/")
    if any(p in ("", ".", "..") for p in parts) or "\\" in key or "\x00" in key:
        return None                              # one clean path only: no "./", "//" or "..", which could reach elsewhere
    if parts[0].lower() in ("orig", "originals"):
        return None                              # photos as taken (kept under media/orig/ by an early test build) are never served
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


def store_image(school_code: str, kind: str, data: bytes) -> dict:
    """Store the photo as uploaded (private, untouched: full quality, for later re-cropping) plus the copies the app
    shows. Returns {"url": the /media path to save on the record, "fill_url": the filled banner copy (banners only),
    "width"/"height": the photo as taken}."""
    if not data:
        raise ValueError("No image was uploaded.")
    if len(data) > MAX_UPLOAD:
        raise ValueError(TOO_BIG)
    out = process_all(data, kind)
    # One flat path segment (so /media/{key} is a single segment): the school code stays as a prefix for lifecycle/clean-up.
    base = f"{school_code}_{kind}_{date.today():%Y%m}_{secrets.token_hex(8)}"
    fmt = (Image.open(io.BytesIO(data)).format or "").upper()
    # the photo as taken, untouched, kept where /media can't reach it (it can hold the camera's location)
    _put(f"{base}.{_ORIGINAL_EXT.get(fmt, 'bin')}", data, Image.MIME.get(fmt, "application/octet-stream"), private=True)
    small, ext, ct = out["main"]
    _put(f"{base}.{ext}", small, ct)
    res = {"url": f"/media/{base}.{ext}", "width": out["size"][0], "height": out["size"][1]}
    if "fill" in out:
        fb, fext, fct = out["fill"]
        _put(f"{base}_fill.{fext}", fb, fct)
        res["fill_url"] = f"/media/{base}_fill.{fext}"
    return res
