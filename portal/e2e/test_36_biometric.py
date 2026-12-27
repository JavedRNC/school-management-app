"""F56 biometric attendance (portal): the principal switches the school's biometric source and sees the
device-approval area, and the choice persists across a reload (TC-P-024). Device approval itself is covered by the
backend tests — a pending device only appears here once a staff member registers one from the app."""
import pytest

from helpers import go, heading, toast


@pytest.mark.tc("TC-P-024", "Principal sets the biometric attendance source and sees the staff-device area")
@pytest.mark.regression
def test_biometric_source_and_devices(principal_page):
    page = principal_page
    go(page, "/school/staff")
    heading(page, "Staff attendance")
    page.get_by_role("tab", name="Location & biometric").click()

    # turn on phone biometric → the staff-device area appears with its empty state
    page.get_by_label("Source").select_option(label="Phone — face / fingerprint + location")
    toast(page, "Staff will confirm attendance with their phone")
    page.get_by_role("heading", name="Staff devices").wait_for()
    page.get_by_text("No devices yet", exact=False).wait_for()

    # the choice persists across a reload
    go(page, "/school/staff")
    page.get_by_role("tab", name="Location & biometric").click()
    assert page.get_by_label("Source").input_value() == "phone"

    # leave the school as we found it
    page.get_by_label("Source").select_option(label="Off")
    toast(page, "Biometric attendance turned off")
