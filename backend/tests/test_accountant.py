"""Accountant role (F-accountant): a finance staff user with fees + payroll, configurable by the principal.

Verifies the seeded accountant (login `accounts`) can use fees and payroll, is blocked from the other
areas, and that the principal can re-scope it (revoke payroll).
"""
import os
import tempfile

if not os.getenv("TEST_DATABASE_URL") and "DATABASE_URL" not in os.environ:
    os.environ["DATABASE_URL"] = f"sqlite:///{tempfile.NamedTemporaryFile(suffix='.db', delete=False).name}"
elif os.getenv("TEST_DATABASE_URL"):
    os.environ["DATABASE_URL"] = os.environ["TEST_DATABASE_URL"]
os.environ["SEED_DEMO"] = "1"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402


def login(c, lid, code="DEMO01", pw="demo123"):
    r = c.post("/auth/login", json={"school_code": code, "login_id": lid, "password": pw})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}


@pytest.fixture(scope="module")
def c():
    from sqlalchemy import MetaData

    from app.db import engine

    md = MetaData()
    md.reflect(bind=engine)
    md.drop_all(bind=engine)
    with TestClient(app) as client:
        yield client


@pytest.mark.tc("TC-B-206", "Accountant: default permissions are fees + payroll only")
def test_accountant_default_permissions(c):
    h = login(c, "accounts")
    perms = c.get("/school/me", headers=h).json()["permissions"]
    assert perms.get("fees") == "edit"
    assert perms.get("payroll") == "edit"
    for area in ("attendance", "exams", "people", "classes", "notices", "settings", "leaves"):
        assert perms.get(area, "none") == "none", f"{area} should be none for an accountant"


@pytest.mark.tc("TC-B-207", "Accountant can use fees and payroll, but not other staff areas")
def test_accountant_access(c):
    h = login(c, "accounts")
    # Allowed: fees + payroll
    assert c.get("/fees/config", headers=h).status_code == 200
    assert c.get("/payroll/runs", headers=h).status_code == 200
    assert c.get("/payroll/staff", headers=h).status_code == 200
    # Blocked: attendance, people writes, settings
    assert c.get("/staff-attendance/day", headers=h).status_code in (403, 404)
    assert c.post("/users", json={"role": "teacher", "name": "X", "login_id": "zzz9", "password": "secret12"},
                  headers=h).status_code == 403


@pytest.mark.tc("TC-B-208", "Accountant can read any staff payslip (not just their own)")
def test_accountant_reads_payslips(c):
    h = login(c, "accounts")
    runs = c.get("/payroll/runs", headers=h).json()["runs"]
    final = next((r for r in runs if r["status"] in ("final", "paid") or r.get("paid")), runs[0] if runs else None)
    if not final:
        pytest.skip("no payroll run seeded")
    slips = c.get(f"/payroll/runs/{final['id']}", headers=h).json().get("payslips", [])
    if not slips:
        pytest.skip("no payslips in the run")
    other = slips[0]["id"]
    assert c.get(f"/payroll/payslips/{other}", headers=h).status_code == 200


@pytest.mark.tc("TC-B-209", "Principal can re-scope an accountant (revoke payroll)")
def test_principal_rescopes_accountant(c):
    ph = login(c, "principal")
    acc = next(u for u in c.get("/users", headers=ph).json() if u["login_id"] == "accounts")
    r = c.put(f"/users/{acc['id']}", json={"permissions": {"fees": "edit", "payroll": "none"}}, headers=ph)
    assert r.status_code == 200, r.text
    ah = login(c, "accounts")
    assert c.get("/fees/config", headers=ah).status_code == 200
    assert c.get("/payroll/runs", headers=ah).status_code == 403   # payroll now revoked
    # restore for other tests
    c.put(f"/users/{acc['id']}", json={"permissions": {"fees": "edit", "payroll": "edit"}}, headers=ph)
