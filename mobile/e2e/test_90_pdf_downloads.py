"""PDF downloads in the browser (the PWA): payslip and fee receipt.

These guard the web PDF path. On web, expo-print only calls window.print() on the whole app and
never builds a file, so an installed iOS PWA downloaded/printed nothing. The app now builds a real
PDF in the browser (jspdf + html2canvas) and downloads it; these tests click the button and check a
valid PDF actually comes down.
"""
from pathlib import Path

import pytest
from playwright.sync_api import expect

from conftest import DEMO, DEMO_PW, WEB, call, dismiss_popups, go, sign_in_demo, token_for


def _is_pdf(download) -> bytes:
    """Save a captured download and assert it is a real, non-trivial PDF."""
    data = Path(download.path()).read_bytes()
    assert data[:5] == b"%PDF-", f"not a PDF: {data[:20]!r}"
    assert len(data) > 3000, f"PDF suspiciously small ({len(data)} bytes)"
    return data


def _manual_sign_in(page, login_id):
    page.goto(WEB + "/")
    boxes = page.get_by_role("textbox")
    expect(boxes.first).to_be_visible()
    boxes.nth(0).fill(DEMO)
    boxes.nth(1).fill(login_id)
    boxes.nth(2).fill(DEMO_PW)
    page.get_by_role("button", name="Sign in", exact=True).click()
    page.wait_for_url(lambda u: "/login" not in u and u.rstrip("/") != WEB, timeout=20000)
    dismiss_popups(page)


@pytest.mark.tc("TC-A-038", "Teacher downloads a payslip PDF in the browser")
@pytest.mark.sanity
@pytest.mark.regression
def test_payslip_pdf_download(phone):
    _, mine = call("GET", "/payroll/me", token_for("T001"))
    paid = [p for p in mine["payslips"] if p["status"] == "paid" and p["run_status"] != "draft"]
    if not paid:
        pytest.skip("no paid payslip in the demo data to download")
    slip = paid[0]

    sign_in_demo(phone, "Teacher", "Attendance & marks")
    go(phone, f"/more/payroll/slip/{slip['id']}")

    # TC-A-038.1 — The slip opens and shows a single Download button (no Share / Print)
    expect(phone.get_by_text("Payslip").first).to_be_visible()
    download_btn = phone.get_by_role("button", name="Download PDF")
    expect(download_btn).to_be_visible()
    assert phone.get_by_role("button", name="Share PDF").count() == 0
    assert phone.get_by_role("button", name="Print").count() == 0

    # TC-A-038.2 — Clicking it downloads a real PDF built in the browser
    with phone.expect_download(timeout=40000) as dl:
        download_btn.click()
    _is_pdf(dl.value)
    assert not phone.errors, phone.errors  # type: ignore[attr-defined]


@pytest.mark.tc("TC-A-039", "Staff downloads a fee receipt PDF in the browser")
@pytest.mark.sanity
@pytest.mark.regression
def test_receipt_pdf_download(phone):
    prin = token_for("principal")
    _, pays = call("GET", "/fees/payments", prin,
                   query={"status": "confirmed", "date_from": "2000-01-01", "date_to": "2100-12-31"})
    with_receipt = [r for r in pays.get("rows", []) if r.get("receipt_no")]
    if not with_receipt:
        pytest.skip("no confirmed payment with a receipt in the demo data")
    pid = with_receipt[0]["id"]

    _manual_sign_in(phone, "principal")
    go(phone, f"/more/fees/receipt/{pid}")

    # TC-A-039.1 — The receipt opens and offers Save PDF
    expect(phone.get_by_text("Receipt").first).to_be_visible()
    save_btn = phone.get_by_role("button", name="Save PDF on phone")
    expect(save_btn).to_be_visible()

    # TC-A-039.2 — Saving downloads a real PDF built in the browser
    with phone.expect_download(timeout=40000) as dl:
        save_btn.click()
    _is_pdf(dl.value)
    assert not phone.errors, phone.errors  # type: ignore[attr-defined]
