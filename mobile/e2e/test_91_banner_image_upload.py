"""Banner image upload in the browser (the PWA).

The mobile/PWA banner editor used to offer only an "paste an https link" field with a placeholder
saying photo upload wasn't available. It now has a real Upload photo button (expo-document-picker ->
POST /uploads/image). This signs in as a principal, opens the banner editor and uploads an image.
"""
import tempfile
from pathlib import Path

import pytest
from playwright.sync_api import expect

from conftest import DEMO, DEMO_PW, WEB, dismiss_popups, go


def _png(path: Path) -> Path:
    from PIL import Image

    Image.new("RGB", (480, 240), (18, 58, 110)).save(path)
    return path


def _sign_in(page, login_id):
    page.goto(WEB + "/")
    boxes = page.get_by_role("textbox")
    expect(boxes.first).to_be_visible()
    boxes.nth(0).fill(DEMO)
    boxes.nth(1).fill(login_id)
    boxes.nth(2).fill(DEMO_PW)
    page.get_by_role("button", name="Sign in", exact=True).click()
    page.wait_for_url(lambda u: "/login" not in u and u.rstrip("/") != WEB, timeout=20000)
    dismiss_popups(page)


@pytest.mark.tc("TC-A-040", "Principal uploads a banner image in the browser")
@pytest.mark.sanity
@pytest.mark.regression
def test_banner_image_upload(phone, tmp_path):
    _sign_in(phone, "principal")
    go(phone, "/more/banners")

    # Open the banner editor (the FAB; click the button, not its inner text node)
    fab = phone.get_by_role("button", name="New banner")
    (fab.first if fab.count() else phone.get_by_text("New banner").first).click(force=True)

    # TC-A-040.1 — The editor now shows an Upload photo button (not the old "paste a link" message)
    upload = phone.get_by_role("button", name="Upload photo")
    expect(upload).to_be_visible(timeout=10000)
    assert phone.get_by_text("Photo upload will come once image storage is connected").count() == 0

    # TC-A-040.3 — A photo of another shape (and smaller than the banner) gets a warning; Cancel uploads nothing
    png = _png(tmp_path / "banner.png")
    with phone.expect_file_chooser() as fc:
        upload.click()
    fc.value.set_files(str(png))
    expect(phone.get_by_text("Check this photo")).to_be_visible(timeout=10000)
    expect(phone.get_by_text("different shape from the banner", exact=False)).to_be_visible()
    expect(phone.get_by_text("may look blurry", exact=False)).to_be_visible()
    phone.get_by_role("button", name="Cancel", exact=True).click()
    expect(phone.get_by_text("Check this photo")).to_have_count(0)
    expect(phone.get_by_role("button", name="Upload photo")).to_be_visible()

    # TC-A-040.2 — Upload anyway uploads it and the editor shows the uploaded image (Change photo)
    with phone.expect_file_chooser() as fc:
        upload.click()
    fc.value.set_files(str(png))
    phone.get_by_role("button", name="Upload anyway").click()
    expect(phone.get_by_role("button", name="Change photo")).to_be_visible(timeout=30000)
    assert phone.get_by_text("Could not upload that photo.").count() == 0

    # TC-A-040.4 — The whole photo is the default; "Fill the banner" can be chosen
    expect(phone.get_by_text("Whole photo", exact=True)).to_be_visible()
    phone.get_by_text("Fill the banner", exact=True).click()

    # TC-A-040.5 — Publishing first shows how the chosen people will see it, with Cancel or Publish
    title = phone.get_by_label("Title")
    (title.first if title.count() else phone.get_by_role("textbox").first).fill("Photo test banner")
    phone.get_by_role("button", name="Publish banner").click()
    expect(phone.get_by_text("Publish this banner?")).to_be_visible(timeout=10000)
    expect(phone.get_by_text("How everyone will see it on the home screen")).to_be_visible()
    phone.get_by_role("button", name="Cancel", exact=True).last.click()
    expect(phone.get_by_text("Publish this banner?")).to_have_count(0)
    assert not phone.errors, phone.errors  # type: ignore[attr-defined]
