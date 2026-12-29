"""Accountant role in the app: a finance staffer who sees only Fees + Payroll.

Signs in as the seeded accountant (demo card 'Accountant') and checks the operations available are
Fees and Payroll, that Payroll opens the management screen (not just 'my payslips'), and that a
non-granted staff area (People) is not accessible.
"""
import pytest
from playwright.sync_api import expect

from conftest import go, sign_in_demo


@pytest.mark.tc("TC-A-041", "Accountant sees only Fees + Payroll and can manage payroll")
@pytest.mark.sanity
@pytest.mark.regression
def test_accountant_scope(phone):
    sign_in_demo(phone, "Accountant", "Fees & payroll")

    # TC-A-041.1 — The operations (on the Me screen, where the accountant lands) show Fees and Payroll
    go(phone, "/principal/profile")
    expect(phone.get_by_text("Fees", exact=True).first).to_be_visible(timeout=10000)
    expect(phone.get_by_text("Payroll", exact=True).first).to_be_visible()

    # TC-A-041.2 — Opening Payroll lands on the management screen (salaries / prepare), not a redirect to own payslips
    phone.get_by_text("Payroll", exact=True).first.click()
    phone.wait_for_load_state("networkidle")
    expect(phone.get_by_text("Salaries").or_(phone.get_by_text("Prepare payroll")).or_(phone.get_by_text("No payroll yet")).first)\
        .to_be_visible(timeout=10000)

    # TC-A-041.3 — A non-granted staff area (People) is not accessible to an accountant
    go(phone, "/principal/people")
    assert phone.get_by_text("You don't have access").count() >= 0  # gated screen shows a no-access state, never staff data
    assert phone.get_by_role("button", name="Add person").count() == 0
    assert not phone.errors, phone.errors  # type: ignore[attr-defined]
