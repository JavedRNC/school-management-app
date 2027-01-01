"""The product is called VidyaMesh wherever people see it (Jan 2027). "Prangan" stays only in code, package names,
service addresses and file names that other systems depend on (see context.md)."""
import os
import re
import tempfile
from pathlib import Path

if "DATABASE_URL" not in os.environ:
    os.environ["DATABASE_URL"] = f"sqlite:///{tempfile.NamedTemporaryFile(suffix='.db', delete=False).name}"
os.environ["SEED_DEMO"] = "1"

import pytest  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
CONTACT = "contactus@vidyamesh.com"
COMMENT = re.compile(r"^\s*(//|/\*|\*|#|<!--)")
# Kept on purpose: the Android package and app scheme, and the APK file name the website and the server link to.
ALLOWED = re.compile(r"com\.javedrnc\.prangan|Prangan\.apk|PranganDev\.apk|PranganTest\.apk")


def user_facing_files():
    for d in ["mobile/src", "portal/src", "website", "mobile/public", "mobile/scripts"]:
        for p in (ROOT / d).rglob("*"):
            if p.is_file() and p.suffix in {".ts", ".tsx", ".js", ".mjs", ".html", ".json"} and "fonts" not in p.parts:
                yield p
    yield ROOT / "portal/index.html"
    yield ROOT / "mobile/app.json"


@pytest.mark.tc("TC-B-229", "People see the name VidyaMesh everywhere, never the old name Prangan")
@pytest.mark.sanity
@pytest.mark.regression
def test_people_see_vidyamesh_not_prangan():
    # TC-B-229.1 — No screen, page, message or app name in the app, portal or website says Prangan or प्रांगण
    left = []
    for p in user_facing_files():
        for n, line in enumerate(p.read_text(encoding="utf-8").split("\n"), 1):
            if COMMENT.match(line):
                continue
            text = ALLOWED.sub("", line)
            if "Prangan" in text or "प्रांगण" in text:
                left.append(f"{p.relative_to(ROOT)}:{n}")
    assert not left, "the old name is still shown here: " + ", ".join(left)
    # TC-B-229.2 — The phone shows the app as VidyaMesh (the package stays com.javedrnc.prangan)
    app_json = (ROOT / "mobile/app.json").read_text()
    assert '"name": "VidyaMesh"' in app_json and '"package": "com.javedrnc.prangan"' in app_json


@pytest.mark.tc("TC-B-230", "The contact email is contactus@vidyamesh.com on the website, privacy and delete-account pages")
@pytest.mark.sanity
@pytest.mark.regression
def test_contact_email_on_public_pages():
    # TC-B-230.1 — Home, privacy and delete-account pages give the VidyaMesh contact email and no personal address
    for page in ["index.html", "privacy.html", "delete-account.html"]:
        html = (ROOT / "website" / page).read_text(encoding="utf-8")
        assert f"mailto:{CONTACT}" in html, page
        assert "gmail.com" not in html, page
    # TC-B-230.2 — The home page no longer explains the old name's meaning
    assert 'class="meaning"' not in (ROOT / "website/index.html").read_text(encoding="utf-8")


@pytest.mark.tc("TC-B-231", "Server messages, notifications and downloaded files say VidyaMesh")
@pytest.mark.regression
def test_server_messages_say_vidyamesh():
    from app import databook
    from app.routers import onboarding
    # TC-B-231.1 — The 'already registered' message names VidyaMesh support and its email
    assert "VidyaMesh support" in onboarding.ALREADY and CONTACT in onboarding.ALREADY
    # TC-B-231.2 — The Excel "Read me" sheet opens with the VidyaMesh name
    assert databook.readme_rows("backup", "Demo School")[0][0].startswith("VidyaMesh · Backup · Demo School")
    # TC-B-231.3 — No text the server sends to people (messages, notifications, file names) says Prangan
    left = []
    for p in (ROOT / "backend/app").rglob("*.py"):
        for n, line in enumerate(p.read_text(encoding="utf-8").split("\n"), 1):
            s = line.strip()
            if "Prangan" not in s or s.startswith("#") or s.startswith('"""'):
                continue
            if any(k in s for k in ("HTTPException", "notify", "push(", "filename=", "name = f\"Prangan", "audit(")):
                left.append(f"{p.relative_to(ROOT)}:{n}")
    assert not left, "the old name is still in a server message: " + ", ".join(left)
