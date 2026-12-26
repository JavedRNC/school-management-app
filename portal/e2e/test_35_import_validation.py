"""Excel import: the portal shows every validation error up-front and saves nothing (TC-P-022).

Uploads a pre-built bad workbook (portal/e2e/fixtures/bad_import.xlsx) that breaks one rule of each kind — over-length
name & class, a control/invisible character, a missing required name, a disallowed role, and bad phone/email/blood —
then checks the file and asserts each problem is listed and that nothing was saved.
"""
import pathlib

import pytest

from helpers import go, heading

FIXTURE = str(pathlib.Path(__file__).parent / "fixtures" / "bad_import.xlsx")


@pytest.mark.tc("TC-P-022", "Import preview lists every validation error (length, characters, required, allowed values) and saves nothing")
@pytest.mark.regression
def test_import_validation_errors_are_shown(principal_page):
    page = principal_page
    go(page, "/school/data")
    heading(page, "Import & export")
    page.set_input_files("#import-file", FIXTURE)
    page.get_by_role("button", name="Check the file").click()
    page.get_by_text("Nothing was saved", exact=False).wait_for()
    body = page.locator("body").inner_text().lower()
    for frag in ("too long", "invalid characters", "is required",
                 "teacher, vice principal or coordinator", "10-digit", "a+, a-"):
        assert frag in body, f"the import error for “{frag}” should be shown to the user"


@pytest.mark.tc("TC-P-023", "Import preview offers a downloadable marked-up copy of the file with per-row problems")
@pytest.mark.regression
def test_import_offers_marked_up_file(principal_page):
    page = principal_page
    go(page, "/school/data")
    heading(page, "Import & export")
    page.set_input_files("#import-file", FIXTURE)
    page.get_by_role("button", name="Check the file").click()
    page.get_by_text("Nothing was saved", exact=False).wait_for()
    btn = page.locator("#download-marked")
    btn.wait_for()
    assert "marked-up" in page.locator("body").inner_text().lower()
    with page.expect_download() as dl:          # it really downloads an .xlsx
        btn.click()
    assert dl.value.suggested_filename.endswith(".xlsx")
