"""One account used by several people at once, and replies that travel compressed (Dec-31 speed and safety fixes)."""
import json

import pytest

from conftest import API, PRINCIPAL_PW, SCHOOL_CODE, _close, _open, call, ok
from helpers import go, heading, sign_in, token_of


@pytest.mark.tc("TC-P-075", "Three people signed in to one principal account at the same time all keep working")
@pytest.mark.sanity
@pytest.mark.regression
def test_shared_principal_account(browser, school, request):
    opened = [_open(browser) for _ in range(3)]                    # three browsers: three people, one principal login
    try:
        # TC-P-075.1 — All three sign in with the same login ID and password
        for _, pg in opened:
            sign_in(pg, SCHOOL_CODE, "principal", PRINCIPAL_PW)
            heading(pg, "E2E Test School")
        tokens = [token_of(pg) for _, pg in opened]
        assert len(set(tokens)) == 3                                   # each browser has its own session
        # TC-P-075.2 — All three work side by side, and the first is not signed out by the later sign-ins
        for path, title in (("/school/people", "People"), ("/school/classes", "Classes & subjects"), ("/school/fees", "Fees")):
            for _, pg in opened:
                go(pg, path)
                heading(pg, title)
                pg.locator(".skel").first.wait_for(state="detached")
                assert pg.locator(".alert.bad").count() == 0, f"{path} shows an error"
        first = opened[0][1]
        first.reload()
        heading(first, "Fees")                                         # still signed in after a reload
        assert all(call("GET", "/auth/me", t)[0] == 200 for t in tokens)
    finally:
        for ctx, pg in opened:
            _close(ctx, pg, request)


@pytest.mark.tc("TC-P-076", "The portal's data comes compressed from the server")
@pytest.mark.regression
def test_replies_are_compressed(principal_page, school, seeded):
    page = principal_page
    go(page, "/school/people")
    heading(page, "People")
    # TC-P-076.1 — A list reply is gzip (or brotli/zstd, if the host's edge re-packs it) and still reads correctly
    t = school["principal"]["token"]
    assert len(json.dumps(ok(call("GET", "/users", t)))) > 1500            # big enough to be compressed (seeded people)
    with page.expect_response(lambda r: r.url == API + "/users" and r.request.method == "GET") as got:
        page.evaluate("""async ([api, token]) => { const r = await fetch(api + '/users', {headers: {Authorization: 'Bearer ' + token}});
                                                    return (await r.json()).length; }""", [API, token_of(page)])
    r = got.value
    assert r.status == 200
    enc = r.all_headers().get("content-encoding", "")
    assert enc in ("gzip", "br", "zstd"), f"the list was sent uncompressed (content-encoding: {enc!r})"
    assert isinstance(r.json(), list) and len(r.json()) >= 1
    # TC-P-076.2 — Personal data is still never stored in caches along the way
    assert "no-store" in r.all_headers().get("cache-control", "")
    assert ok(call("GET", "/auth/me", t))["role"] == "principal"


def _big_png(w, h):
    """A real PNG of about w×h×3 bytes: random pixels don't compress, like a camera photo."""
    import os
    import struct
    import zlib
    raw = b"".join(b"\x00" + os.urandom(w * 3) for _ in range(h))

    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(raw, 1)) + chunk(b"IEND", b"")


@pytest.mark.tc("TC-P-077", "A 5 MB phone photo uploads in the portal (photos up to 10 MB)")
@pytest.mark.regression
def test_big_photo_uploads(principal_page, school):
    from helpers import confirm, dialog, toast
    page = principal_page
    go(page, "/school/banners")
    heading(page, "Banners")
    page.get_by_role("button", name="New banner").click()
    form = dialog(page)
    photo = _big_png(1600, 1100)
    assert 4.5 * 1024 * 1024 < len(photo) < 10 * 1024 * 1024, len(photo)
    # TC-P-077.1 — The photo of about 5 MB goes through (it used to be refused over 1 MB) and shows in the preview
    form.locator('input[type="file"]').set_input_files(files=[{"name": "camera.png", "mimeType": "image/png", "buffer": photo}])
    confirm(page, "Upload anyway")                                                # a 16:11 photo isn't banner-shaped
    toast(page, "Photo added and auto-fitted to size")
    img = form.get_by_test_id("banner-card").locator("img")
    img.wait_for()
    page.wait_for_function("(img) => img.complete && img.naturalWidth === 2400", arg=img.element_handle())
    form.get_by_role("button", name="Cancel").click()                             # nothing is published
