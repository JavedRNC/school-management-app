"""Phase 4: period timings (F28), add many people (F29), Excel import (F30), backup & restore (F31)."""
import io
import os
import tempfile

if not os.getenv("TEST_DATABASE_URL") and "DATABASE_URL" not in os.environ:
    os.environ["DATABASE_URL"] = f"sqlite:///{tempfile.NamedTemporaryFile(suffix='.db', delete=False).name}"
elif os.getenv("TEST_DATABASE_URL"):
    os.environ["DATABASE_URL"] = os.environ["TEST_DATABASE_URL"]
os.environ["SEED_DEMO"] = "1"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from openpyxl import load_workbook  # noqa: E402

from app.main import app  # noqa: E402


@pytest.fixture(scope="module")
def c():
    from sqlalchemy import MetaData

    from app.db import engine

    md = MetaData()
    md.reflect(bind=engine)
    md.drop_all(bind=engine)
    import app.routers.data as data_router

    data_router.EXPORT_GAP = 0
    with TestClient(app) as client:
        yield client


def login(c, lid, code="DEMO01", pw="demo123"):
    r = c.post("/auth/login", json={"school_code": code, "login_id": lid, "password": pw})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}


def book(content: bytes):
    return load_workbook(io.BytesIO(content))


def to_bytes(wb) -> bytes:
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def upload(c, h, content, mode="merge", confirm=False, code="", url="/data/import", password=""):
    return c.post(url, headers=h, files={"file": ("school.xlsx", content)},
                  data={"mode": mode, "confirm": str(confirm).lower(), "confirm_code": code, "password": password})


# ================================================================ F28
@pytest.mark.tc("TC-B-031", "Bell schedule")
@pytest.mark.regression
def test_bell_schedule(c):
    h = login(c, "principal")
    b = c.get("/school/bell", headers=h).json()
    assert b["configured"] and len([s for s in b["default"] if s["kind"] == "period"]) == 6
    assert b["default"][3]["period"] == 3 and b["default"][2]["period"] is None     # break isn't numbered
    bad = [{"kind": "period", "start": "09:00", "end": "08:00"}]
    assert "ends before" in c.put("/school/bell", json={"day": -1, "slots": bad}, headers=h).json()["detail"]
    overlap = [{"kind": "period", "start": "08:00", "end": "09:00"}, {"kind": "period", "start": "08:30", "end": "09:30"}]
    assert c.put("/school/bell", json={"day": -1, "slots": overlap}, headers=h).status_code == 400
    # Saturday with 3 periods conflicts with the seeded timetable (5 periods) → 409 naming the periods
    sat = [{"kind": "period", "start": f"{8 + i:02d}:00", "end": f"{8 + i:02d}:40"} for i in range(3)]
    r = c.put("/school/bell", json={"day": 5, "slots": sat}, headers=h)
    assert r.status_code == 409 and "Sat period 4" in r.json()["detail"]
    # 5 periods on Saturday is fine; timetable can't use period 6 there
    sat5 = [{"kind": "period", "start": f"{8 + i:02d}:00", "end": f"{8 + i:02d}:40"} for i in range(5)]
    assert c.put("/school/bell", json={"day": 5, "slots": sat5}, headers=h).json()["overrides"]["5"][4]["end"] == "12:40"
    classes = c.get("/classes", headers=h).json()
    asg = c.get("/assignments", headers=h).json()[0]
    r = c.put("/timetable", json={"class_id": classes[0]["id"], "day": 5, "period": 6, "subject_id": asg["subject_id"],
                                  "teacher_id": asg["teacher_id"]}, headers=h)
    assert r.status_code == 400 and "only 5 periods" in r.json()["detail"]
    assert c.delete("/school/bell/5", headers=h).json()["overrides"] == {}
    # teachers can read, not change
    ht = login(c, "T001")
    assert c.get("/school/bell", headers=ht).status_code == 200
    assert c.put("/school/bell", json={"day": -1, "slots": sat5}, headers=ht).status_code == 403


@pytest.mark.tc("TC-B-032", "Timetable rejects teacher of other school")
@pytest.mark.regression
def test_timetable_rejects_teacher_of_other_school(c):
    h = login(c, "principal")
    h2 = login(c, "principal", "DEMO02")
    other_teacher = next(u for u in c.get("/users?role=teacher", headers=h2).json())
    cl = c.get("/classes", headers=h).json()[0]
    sub = c.get("/subjects", headers=h).json()[0]
    r = c.put("/timetable", json={"class_id": cl["id"], "day": 0, "period": 1, "subject_id": sub["id"], "teacher_id": other_teacher["id"]}, headers=h)
    assert r.status_code == 400


# ================================================================ F29
@pytest.mark.tc("TC-B-033", "Bulk add students with parents")
@pytest.mark.regression
def test_bulk_add_students_with_parents(c):
    h = login(c, "principal")
    rows = [{"name": "Riya Sen", "login_id": "2026201", "class": "8-A", "roll_no": 40, "parent_name": "Amit Sen", "parent_mobile": "+91 98111-22233"},
            {"name": "Kabir Sen", "login_id": "2026202", "class": "8-B", "roll_no": 41, "parent_mobile": "9811122233", "dob": "05/06/2013"},
            {"name": "", "login_id": "2026001", "class": "12-Z", "dob": "31/02/2010", "blood_group": "Z+"},
            {"name": "Dup", "login_id": "2026201", "class": "8-A"}]
    r = c.post("/users/bulk", json={"role": "student", "rows": rows}, headers=h).json()
    assert not r["ok"]
    fields = {(e["row"], e["field"]) for e in r["errors"]}
    assert {(3, "name"), (3, "class"), (3, "dob"), (3, "blood_group"), (3, "login_id"), (4, "login_id")} <= fields
    assert c.post("/users/bulk", json={"role": "student", "rows": rows, "dry_run": False}, headers=h).json()["ok"] is False
    assert not [u for u in c.get("/users?role=student", headers=h).json() if u["login_id"] == "2026201"]   # nothing saved
    r = c.post("/users/bulk", json={"role": "student", "rows": rows[:2], "dry_run": False}, headers=h).json()
    assert r["ok"] and r["by_role"] == {"parent": {"add": 1, "update": 0}, "student": {"add": 2, "update": 0}}
    creds = {x["login_id"]: x["password"] for x in r["credentials"]}
    assert set(creds) == {"9811122233", "2026201", "2026202"}
    rp = c.post("/auth/login", json={"school_code": "DEMO01", "login_id": "9811122233", "password": creds["9811122233"]}).json()
    assert rp["user"]["must_change_password"]
    me = c.get("/me/children", headers={"Authorization": f"Bearer {rp['token']}"})
    assert me.status_code in (200, 403)   # consent may be required first; link checked below
    parent = next(u for u in c.get("/users?role=parent", headers=h).json() if u["login_id"] == "9811122233")
    assert len(parent["children_ids"]) == 2


@pytest.mark.tc("TC-B-034", "Bulk add teachers permissions")
@pytest.mark.regression
def test_bulk_add_teachers_permissions(c):
    h = login(c, "principal")
    rows = [{"name": "New Teacher", "login_id": "T101", "phone": "9876543210", "email": "t101@school.in"}]
    assert c.post("/users/bulk", json={"role": "teacher", "rows": rows, "dry_run": False}, headers=h).json()["ok"]
    hv = login(c, "vp")   # VP has people:edit but can't add VPs/coordinators
    assert c.post("/users/bulk", json={"role": "teacher", "rows": [{"name": "X", "login_id": "T102"}]}, headers=hv).json()["ok"]
    assert c.post("/users/bulk", json={"role": "coordinator", "rows": [{"name": "X", "login_id": "C9"}]}, headers=hv).status_code == 403
    assert c.post("/users/bulk", json={"role": "principal", "rows": [{"name": "X", "login_id": "P9"}]}, headers=h).status_code == 400
    assert c.post("/users/bulk", json={"role": "teacher", "rows": rows}, headers=login(c, "T001")).status_code == 403
    assert c.post("/users/bulk", json={"role": "teacher", "rows": [{"name": "Y", "login_id": "x" * 70}]}, headers=h).json()["ok"] is False


# ================================================================ F30 template import (fresh setup on DEMO02)
def fill_template(c, h) -> bytes:
    wb = book(c.get("/data/template", headers=h).content)
    assert "_vault" not in wb.sheetnames and "Attendance" not in wb.sheetnames
    wb["Classes"].append(["6-A", "E201", 1200, "Yes"])
    wb["Classes"].append(["7-A", "", None, "Yes"])
    wb["Subjects"].append(["Hindi", "Yes"])
    wb["Staff"].append(["E201", "Sunita Verma", "Teacher", "9876500101", "", "", "1985-04-12", "B+", "", "Yes"])
    wb["Staff"].append(["E202", "Rakesh Jha", "Teacher", "", "", "", "", "", "", "Yes"])
    wb["Students"].append(["S101", "Aman Gupta", "6-A", 1, "2014-02-01", "O+", "", "", "Ravi Gupta", "9876500201", "Father", "Yes"])
    wb["Students"].append(["S102", "=HYPERLINK(\"http://evil\",\"x\")", "6-A", 2, "", "", "", "", "Ravi Gupta", "9876500201", "Father", "Yes"])
    wb["Students"].cell(wb["Students"].max_row, 2).data_type = "s"     # typed as text, as a spreadsheet app would store it
    wb["Students"].append(["S103", "Neha Roy", "7-A", 1, "", "", "", "", "", "", "", "Yes"])
    wb["Teaching"].append(["6-A", "Hindi", "E201"])
    for i, (st, en) in enumerate([("08:00", "08:45"), ("08:45", "09:30"), ("09:30", "09:45"), ("09:45", "10:30")]):
        wb["Period timings"].append(["All days", "Break" if i == 2 else "Period", "Recess" if i == 2 else "", st, en])
    wb["Timetable"].append(["6-A", "Sun", 1, "Hindi", "E201"])
    wb["Timetable"].append(["6-A", "Mon", 3, "Hindi", "E202"])
    wb["Holidays"].append(["Diwali", "festival", "2026-11-08", "2026-11-10", "Yes", "", "Yes"])
    return to_bytes(wb)


@pytest.mark.tc("TC-B-035", "Template import preview then commit")
@pytest.mark.regression
def test_template_import_preview_then_commit(c):
    h = login(c, "principal", "DEMO02")
    content = fill_template(c, h)
    r = upload(c, h, content).json()
    assert r["ok"], r["errors"]
    counts = {s["sheet"]: s for s in r["sheets"]}
    assert counts["Classes"]["add"] == 2 and counts["Students"]["add"] == 3 and counts["Parents"]["add"] == 1
    assert counts["Staff"]["add"] == 2 and counts["Timetable"]["add"] == 2 and counts["Period timings"]["add"] == 1
    assert r["saved"] is False and "credentials" not in r
    assert not [x for x in c.get("/classes", headers=h).json() if x["name"] == "6-A"]     # preview saved nothing
    r = upload(c, h, content, confirm=True).json()
    assert r["saved"] and len(r["credentials"]) == 6       # 2 staff + 3 students + 1 parent
    pw = {x["login_id"]: x["password"] for x in r["credentials"]}
    assert c.post("/auth/login", json={"school_code": "DEMO02", "login_id": "E201", "password": pw["E201"]}).status_code == 200
    cls = {x["name"]: x for x in c.get("/classes", headers=h).json()}
    assert cls["6-A"]["class_teacher_id"]
    names = {u["login_id"]: u["name"] for u in c.get("/users?role=student", headers=h).json()}
    assert names["S102"].startswith("=HYPERLINK")             # stored as plain text
    # exported back with a leading apostrophe → never a live formula
    wb = book(c.get("/data/template", headers=h).content)
    vals = [r[1] for r in wb["Students"].iter_rows(min_row=2, values_only=True)]
    assert any(isinstance(v, str) and v.startswith("'=HYPERLINK") for v in vals)
    assert all(cell.data_type != "f" for row in wb["Students"].iter_rows() for cell in row)
    # importing the same file again = merge: no new rows
    r = upload(c, h, content, confirm=True).json()
    assert r["saved"] and sum(s["add"] for s in r["sheets"]) == 0 and not r["credentials"]


@pytest.mark.tc("TC-B-036", "Import errors save nothing")
@pytest.mark.regression
def test_import_errors_save_nothing(c):
    h = login(c, "principal", "DEMO02")
    wb = book(c.get("/data/template", headers=h).content)
    wb["Students"].append(["S201", "Ok Kid", "6-A", 3, "", "", "", "", "", "", "", "Yes"])
    wb["Students"].append(["S202", "Bad Kid", "9-Z", "x", "31-31-2010", "", "", "", "", "12345", "", "Yes"])
    wb["Staff"].append(["V1", "Vice", "Vice Principal", "", "", "", "", "", "", "Yes"])     # Basic plan: no extra roles
    wb["Timetable"].append(["6-A", "Sun", 9, "Hindi", "E201"])                            # only 3 periods
    wb["Timetable"].append(["7-A", "Sun", 1, "Hindi", "E201"])                            # E201 already in 6-A Sun P1
    r = upload(c, h, to_bytes(wb), confirm=True).json()
    assert not r["ok"] and not r["saved"]
    msgs = " ".join(f"{e['sheet']}:{e['field']}:{e['message']}" for e in r["errors"])
    for frag in ("9-Z", "roll", "Parent mobile", "Extra roles", "only 3 periods", "two classes"):
        assert frag.lower() in msgs.lower(), frag
    assert "S201" not in {u["login_id"] for u in c.get("/users?role=student", headers=h).json()}


@pytest.mark.tc("TC-B-037", "Bad files and permissions")
@pytest.mark.regression
def test_bad_files_and_permissions(c):
    h = login(c, "principal", "DEMO02")
    assert upload(c, h, b"hello").status_code == 400
    assert upload(c, h, b"PK\x03\x04garbage").status_code == 400
    assert upload(c, h, to_bytes(book(c.get("/data/template", headers=h).content)), mode="wipe").status_code == 400
    for who, code in (("T001", "DEMO01"), ("vp", "DEMO01"), ("2026001", "DEMO01")):
        hh = login(c, who, code)
        assert c.get("/data/backup", headers=hh).status_code == 403
        assert c.get("/data/template", headers=hh).status_code == 403
    # admin needs the school's support access
    ha = admin(c)
    sid = next(s["id"] for s in c.get("/admin/schools", headers=ha).json() if s["code"] == "DEMO02")
    assert c.get(f"/admin/schools/{sid}/data/backup", headers=ha).status_code == 403
    assert c.post("/school/support-access", json={"hours": 24}, headers=h).status_code == 200
    assert c.get(f"/admin/schools/{sid}/data/backup", headers=ha).status_code == 200
    c.delete("/school/support-access", headers=h)
    assert c.get(f"/admin/schools/{sid}/data/backup", headers=ha).status_code == 403


def admin(c):
    from app.db import SessionLocal
    from app.models import Role, User
    from app.auth import hash_password
    from sqlalchemy import select

    with SessionLocal() as db:
        a = db.scalar(select(User).where(User.role == Role.admin))
        a.password_hash, a.must_change_password = hash_password("Admin#2026"), False
        db.commit()
    return login(c, "admin", "ADMIN", "Admin#2026")


# ================================================================ F31 backup & restore
@pytest.mark.tc("TC-B-038", "Backup restore round trip keeps passwords")
@pytest.mark.regression
def test_backup_restore_round_trip_keeps_passwords(c):
    h = login(c, "principal")
    b1 = c.get("/data/backup", headers=h)
    assert b1.headers["content-type"].startswith("application/vnd.openxmlformats") and "Backup-DEMO01" in b1.headers["content-disposition"]
    wb = book(b1.content)
    assert wb["_vault"].sheet_state == "hidden" and wb["Attendance"].max_row > 100 and wb["Payments"].max_row > 10
    assert "$2b$" not in str(list(wb["_vault"].values))            # hashes are encrypted, not readable
    # restrict the VP first — a verified restore must keep it restricted
    vp = next(u for u in c.get("/users?role=vice_principal", headers=h).json())
    c.put(f"/users/{vp['id']}", json={"permissions": {"fees": "none", "people": "none"}}, headers=h)
    b1 = c.get("/data/backup", headers=h)
    # replace needs the school code AND the principal's password
    assert upload(c, h, b1.content, mode="replace", confirm=True, code="WRONG", password="demo123").status_code == 400
    assert upload(c, h, b1.content, mode="replace", confirm=True, code="demo01", password="nope").status_code == 400
    r = upload(c, h, b1.content, mode="replace").json()
    assert r["ok"] and r["verified"] and r["saved"] is False
    r = upload(c, h, b1.content, mode="replace", confirm=True, code="demo01", password="demo123").json()
    assert r["saved"] and r["verified"] and r["passwords_kept"] and r["new_logins"] == 0 and r["undo_saved"], r["errors"][:3]
    vp2 = next(u for u in c.get("/users?role=vice_principal", headers=login(c, "principal")).json())
    assert vp2["permissions"]["fees"] == "none" and vp2["permissions"]["people"] == "none"
    # the undo backup was stored and can be downloaded
    hh = login(c, "principal")
    assert c.get("/data/snapshot", headers=hh).json()["exists"]
    assert c.get("/data/snapshot/file", headers=hh).content.startswith(b"PK")
    assert c.post("/auth/login", json={"school_code": "DEMO01", "login_id": "T001", "password": "demo123"}).status_code == 200
    h = login(c, "principal")         # principal kept
    b2 = c.get("/data/backup", headers=h).content

    def rows(content):
        w = load_workbook(io.BytesIO(content), read_only=True)
        return {ws.title: list(ws.iter_rows(values_only=True)) for ws in w.worksheets if ws.title not in ("_meta", "Read me")}
    r1, r2 = rows(b1.content), rows(b2)
    same = {"Students", "Staff", "Parents", "Classes", "Timetable", "Attendance", "Marks", "Fee charges", "Payment split",
            "Holidays", "Bus riders", "Poll answers", "Leaves", "Receipt numbers"}
    refs = {"Fee charges": (0, 3, 7), "Payment split": (0, 1), "Poll answers": (0,)}   # file-local ids differ after restore

    def strip(sheet, rows_):
        drop = refs.get(sheet, ())
        return [tuple(v for i, v in enumerate(r) if i not in drop) for r in rows_]
    for s in same:
        assert strip(s, r1[s]) == strip(s, r2[s]), s
    # fees still add up after restore
    summ = c.get("/fees/summary", headers=h).json()
    assert summ["outstanding"] > 0 and summ["pending_claims"] >= 1


@pytest.mark.tc("TC-B-039", "Edited backup is plain data")
@pytest.mark.regression
def test_edited_backup_is_plain_data(c):
    h = login(c, "principal")
    wb = book(c.get("/data/backup", headers=h).content)
    wb["Staff"].append(["T999", "Planted", "Teacher", "", "", "", "", "", "", "Yes"])
    wb["Staff"].append(["C999", "New Coord", "Coordinator", "", "", "", "", "", "", "Yes"])
    # forge attribution: claim teacher T002 entered a mark
    ws = wb["Marks"]
    ws.append([ws.cell(2, 1).value, ws.cell(2, 2).value, "2026005", "Mathematics", 1, "T002"])
    r = upload(c, h, to_bytes(wb), confirm=True).json()
    assert r["saved"], (r["errors"][:5], r["warnings"])
    assert not r["verified"] and not r["passwords_kept"] and any("can't be verified" in w for w in r["warnings"])
    assert {x["login_id"] for x in r["credentials"]} == {"T999", "C999"}
    coord = next(u for u in c.get("/users?role=coordinator", headers=h).json() if u["login_id"] == "C999")
    assert set(coord["permissions"].values()) == {"none"}        # unverified → no permissions until the principal sets them
    from app.db import SessionLocal
    from app.models import Mark, User
    from sqlalchemy import select
    with SessionLocal() as db:
        t2 = db.scalar(select(User.id).where(User.login_id == "T002"))
        assert not db.scalar(select(Mark.id).where(Mark.entered_by == t2, Mark.score == 1))     # can't be pinned on T002


@pytest.mark.tc("TC-B-040", "Tampered vault is ignored")
@pytest.mark.regression
def test_tampered_vault_is_ignored(c):
    h = login(c, "principal")
    wb = book(c.get("/data/backup", headers=h).content)
    wb["_vault"]["A2"].value = "AAAA" + str(wb["_vault"]["A2"].value)[4:]
    r = upload(c, h, to_bytes(wb)).json()
    assert not r["verified"] and not r["passwords_kept"]


@pytest.mark.tc("TC-B-041", "Other schools backup cannot bring passwords")
@pytest.mark.regression
def test_other_schools_backup_cannot_bring_passwords(c):
    h1 = login(c, "principal")
    h2 = login(c, "principal", "DEMO02")
    content = c.get("/data/backup", headers=h1).content
    r = upload(c, h2, content).json()      # preview only
    assert not r["passwords_kept"] and any("DEMO01" in w for w in r["warnings"])


@pytest.mark.tc("TC-B-042", "Principal row cannot create or hijack")
@pytest.mark.regression
def test_principal_row_cannot_create_or_hijack(c):
    h = login(c, "principal", "DEMO02")
    wb = book(c.get("/data/template", headers=h).content)
    wb["Principal"].append(["evilprincipal", "Evil", "", "", "", "", ""])
    wb["Staff"].append(["principal", "Not me", "Teacher", "", "", "", "", "", "", "Yes"])
    r = upload(c, h, to_bytes(wb)).json()
    assert not r["ok"] and any("principal" in e["message"].lower() for e in r["errors"])
    assert any("evilprincipal" in w for w in r["warnings"])


@pytest.mark.tc("TC-B-043", "Bulk ignores row roles and module rules")
@pytest.mark.regression
def test_bulk_ignores_row_roles_and_module_rules(c):
    h = login(c, "principal", "DEMO02")      # Basic plan: no extra roles
    r = c.post("/users/bulk", json={"role": "teacher", "rows": [{"name": "Sneaky", "login_id": "Z1", "role": "Coordinator"}],
                                    "dry_run": False}, headers=h).json()
    assert r["ok"] and r["by_role"] == {"teacher": {"add": 1, "update": 0}}


@pytest.mark.tc("TC-B-044", "Bad values and backup robustness")
@pytest.mark.regression
def test_bad_values_and_backup_robustness(c):
    h = login(c, "principal", "DEMO02")
    wb = book(c.get("/data/template", headers=h).content)
    for row in wb["Fee setup"].iter_rows(min_row=2):
        if str(row[0].value).startswith("Monthly fee"):
            row[1].value = "nan"
    r = upload(c, h, to_bytes(wb)).json()
    assert not r["ok"] and any("number" in e["message"] for e in r["errors"])
    # control characters typed into the app never break the backup
    ht = login(c, "T001")
    c.post("/leaves", json={"start_date": "2030-01-07", "end_date": "2030-01-07", "leave_type": "sick", "reason": "sick \u0001\u0002"}, headers=ht)
    assert c.get("/data/backup", headers=login(c, "principal")).content.startswith(b"PK")


@pytest.mark.tc("TC-B-045", "Dimension bomb is cheap")
@pytest.mark.regression
def test_dimension_bomb_is_cheap(c):
    import time
    import zipfile
    h = login(c, "principal", "DEMO02")
    good = c.get("/data/template", headers=h).content
    src = zipfile.ZipFile(io.BytesIO(good))
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for i in src.infolist():
            data = src.read(i.filename)
            if i.filename.startswith("xl/worksheets/sheet"):
                import re
                data = re.sub(rb'<dimension ref="[^"]*"', b'<dimension ref="A1:XFD1048576"', data, count=1)
            z.writestr(i, data)
    t = time.time()
    r = upload(c, h, out.getvalue())
    assert r.status_code == 200 and time.time() - t < 15


@pytest.mark.tc("TC-B-046", "Admin rules")
@pytest.mark.regression
def test_admin_rules(c):
    ha = admin(c)
    h1 = login(c, "principal")
    sid = next(s["id"] for s in c.get("/admin/schools", headers=ha).json() if s["code"] == "DEMO01")
    c.put("/school/settings", json={"share_contact_with_admin": True}, headers=h1)
    assert c.get(f"/admin/schools/{sid}/data/backup", headers=ha).status_code == 403    # sharing contacts isn't enough
    c.post("/school/support-access", headers=h1)
    r = c.get(f"/admin/schools/{sid}/data/backup", headers=ha)
    assert r.status_code == 200 and "_vault" not in book(r.content).sheetnames           # never passwords for the admin
    c.delete("/school/support-access", headers=h1)
    c.put("/school/settings", json={"share_contact_with_admin": False}, headers=h1)


@pytest.mark.tc("TC-B-047", "Vault chunks and carriage returns still verify")
@pytest.mark.regression
def test_vault_chunks_and_carriage_returns_still_verify(c):
    from app.databook import vault_open, vault_seal
    for i in range(200):                      # base64 chunks that start with symbols used to break the vault
        sealed = vault_seal("DEMO01", [{"l": "x", "i": i}])
        assert sealed[0].startswith("v") and vault_open("DEMO01", sealed) == [{"l": "x", "i": i}]
        assert vault_open("DEMO02", sealed) is None
    ht = login(c, "T002")
    c.post("/leaves", json={"start_date": "2030-02-04", "end_date": "2030-02-04", "leave_type": "casual", "reason": "line1\r\nline2\rline3"}, headers=ht)
    h = login(c, "principal")
    r = upload(c, h, c.get("/data/backup", headers=h).content).json()
    assert r["verified"] and r["passwords_kept"]


@pytest.mark.tc("TC-B-048", "Unverified history never imported")
@pytest.mark.regression
def test_unverified_history_never_imported(c):
    h = login(c, "principal")
    wb = book(c.get("/data/backup", headers=h).content)
    wb["Read me"]["A1"].value = "edited"
    content = to_bytes(wb)
    r = upload(c, h, content).json()
    assert r["ok"] and not r["verified"] and any("History sheets" in w for w in r["warnings"])
    assert all(s["sheet"] not in ("Payments", "Attendance", "Poll answers") for s in r["sheets"])
    r = upload(c, h, content, mode="replace").json()
    assert not r["ok"] and any("unchanged backup" in e["message"] for e in r["errors"])


@pytest.mark.tc("TC-B-049", "Replace password is throttled")
@pytest.mark.regression
def test_replace_password_is_throttled(c):
    h = login(c, "principal", "DEMO02")
    content = c.get("/data/template", headers=h).content
    for _ in range(5):
        assert upload(c, h, content, mode="replace", confirm=True, code="DEMO02", password="wrong-one").status_code == 400
    assert upload(c, h, content, mode="replace", confirm=True, code="DEMO02", password="demo123").status_code == 429
    from app.db import SessionLocal
    from app.models import User
    from sqlalchemy import select
    with SessionLocal() as db:
        u = db.scalar(select(User).where(User.login_id == "principal", User.school_id == db.scalar(select(User.school_id).where(User.login_id == "S001"))))
        u.locked_until = None
        db.commit()


@pytest.mark.tc("TC-B-183", "Import: over-length values error instead of being silently truncated")
@pytest.mark.regression
def test_import_length_validation(c):
    h = login(c, "principal", "DEMO02")
    wb = book(c.get("/data/template", headers=h).content)
    wb["Classes"].append(["C" * 41, "", None, "Yes"])                         # class name > 40
    wb["Subjects"].append(["S" * 61, "Yes"])                                  # subject > 60
    wb["Staff"].append(["ELEN", "N" * 121, "Teacher", "", "", "A" * 501, "", "", "", "Yes"])  # name>120, address>500
    r = upload(c, h, to_bytes(wb), confirm=True).json()
    assert not r["ok"] and not r["saved"]
    msgs = " ".join(e["message"].lower() for e in r["errors"])
    for frag in ("class name is too long", "subject name is too long", "name is too long", "address is too long"):
        assert frag in msgs, frag
    assert "ELEN" not in {u["login_id"] for u in c.get("/users?role=teacher", headers=h).json()}


@pytest.mark.tc("TC-B-184", "Import: control/invisible characters rejected, Indian-language names accepted")
@pytest.mark.regression
def test_import_charset(c):
    h = login(c, "principal", "DEMO02")
    bad = book(c.get("/data/template", headers=h).content)
    bad["Staff"].append(["EZW", "Bad\u200bName", "Teacher", "", "", "", "", "", "", "Yes"])   # zero-width space
    r = upload(c, h, to_bytes(bad), confirm=True).json()
    assert not r["ok"] and any("invalid characters" in e["message"].lower() for e in r["errors"])
    # a Hindi (Devanagari) name is allowed and imports fine
    ok = book(c.get("/data/template", headers=h).content)
    ok["Staff"].append(["EHINDI", "रवि शर्मा", "Teacher", "9876509999", "", "", "", "", "", "Yes"])
    r2 = upload(c, h, to_bytes(ok), confirm=True).json()
    assert r2["ok"] and r2["saved"], r2.get("errors")
    assert "EHINDI" in {u["login_id"] for u in c.get("/users?role=teacher", headers=h).json()}


@pytest.mark.tc("TC-B-185", "Import: missing required fields and bad allowed-values/formats are all reported")
@pytest.mark.regression
def test_import_required_and_enums(c):
    h = login(c, "principal", "DEMO02")
    wb = book(c.get("/data/template", headers=h).content)
    wb["Staff"].append(["", "No Code", "Teacher", "", "", "", "", "", "", "Yes"])              # login required
    wb["Staff"].append(["EREQ1", "", "Teacher", "", "", "", "", "", "", "Yes"])               # name required
    wb["Staff"].append(["EREQ2", "Bad Role", "Wizard", "", "", "", "", "", "", "Yes"])        # role not allowed
    wb["Staff"].append(["EREQ3", "Bad Fields", "Teacher", "123", "notanemail", "", "", "XY", "", "Yes"])  # phone/email/blood
    r = upload(c, h, to_bytes(wb), confirm=True).json()
    assert not r["ok"] and not r["saved"]
    fields = {(e["sheet"], e["field"]) for e in r["errors"]}
    for f in ("Employee code", "Name", "Role", "Phone", "Email", "Blood group"):
        assert ("Staff", f) in fields, f


@pytest.mark.tc("TC-B-186", "Import: every bad column in a row is reported, with a downloadable marked-up copy")
@pytest.mark.regression
def test_import_marked_up_file(c):
    from app.dataimport import MARK_HEADER
    h = login(c, "principal", "DEMO02")
    wb = book(c.get("/data/template", headers=h).content)
    st = wb["Staff"]
    st.append(["EMANY", "Bad\u200bName", "Wizard", "123", "notanemail", "", "", "ZZ", "", "Yes"])  # 5 bad columns in ONE row
    bad_row = st.max_row
    st.append(["EGOOD", "Fine Teacher", "Teacher", "9876500000", "", "", "", "", "", "Yes"])         # a clean row
    good_row = st.max_row
    r = upload(c, h, to_bytes(wb)).json()
    assert not r["ok"]
    # every bad column in the one row is reported, not just the first
    row_fields = {e["field"] for e in r["errors"] if e["sheet"] == "Staff" and e["row"] == bad_row}
    for f in ("Role", "Name", "Phone", "Email", "Blood group"):
        assert f in row_fields, (f, row_fields)
    # the response carries a marked-up workbook …
    assert r.get("marked_file") and r.get("marked_name", "").endswith(".xlsx")
    import base64
    mwb = load_workbook(io.BytesIO(base64.b64decode(r["marked_file"])))["Staff"]
    assert mwb.cell(1, 1).value == MARK_HEADER                        # extra first column, header
    assert mwb.cell(bad_row, 1).value and ";" in mwb.cell(bad_row, 1).value   # several problems, joined
    assert mwb.cell(good_row, 1).value in (None, "")                 # the clean row is left blank
    assert mwb.cell(bad_row, 2).value == "EMANY"                     # the real data moved one column right


@pytest.mark.tc("TC-B-187", "Import: the marked-up column is ignored on re-upload (fix in place and send back)")
@pytest.mark.regression
def test_import_marked_column_ignored(c):
    from app.dataimport import MARK_HEADER
    h = login(c, "principal", "DEMO02")
    wb = book(c.get("/data/template", headers=h).content)
    st = wb["Staff"]
    st.append(["EKEEP", "Kept Teacher", "Teacher", "9876511111", "", "", "", "", "", "Yes"])
    st.insert_cols(1)                                                # pretend this is a marked-up copy sent back …
    st.cell(1, 1).value = MARK_HEADER                                # … with the first column still present
    st.cell(2, 1).value = "fix me"                                   # stray text in it must not break the import
    r = upload(c, h, to_bytes(wb), confirm=True).json()
    assert r["ok"] and r["saved"], r.get("errors")
    assert "EKEEP" in {u["login_id"] for u in c.get("/users?role=teacher", headers=h).json()}


@pytest.mark.tc("TC-B-188", "Import stress: thousands of fully-broken rows stay up and report every row")
@pytest.mark.regression
def test_import_stress_all_bad(c):
    h = login(c, "principal", "DEMO02")
    wb = book(c.get("/data/template", headers=h).content)
    st = wb["Staff"]
    n = 3000
    first = st.max_row + 1
    for i in range(n):
        st.append([f"E{i}", "Bad\u200bName", "Wizard", "abc", "notmail", "", "", "ZZ", "", "Yes"])  # 5 problems each
    r = upload(c, h, to_bytes(wb)).json()
    assert not r["ok"] and not r["saved"]
    assert r["error_count"] >= n                                     # at least one per row (here ~5x)
    import base64
    mwb = load_workbook(io.BytesIO(base64.b64decode(r["marked_file"])))["Staff"]
    marked = sum(1 for i in range(first, first + n) if mwb.cell(i, 1).value)
    assert marked == n                                               # every broken row is flagged
    assert ";" in mwb.cell(first, 1).value                           # with all of its problems, not just one


@pytest.mark.tc("TC-B-189", "Import at the ceiling: max-length cells and Indian-language names import cleanly")
@pytest.mark.regression
def test_import_max_length_hindi(c):
    h = login(c, "principal", "DEMO02")
    cls = "८" * 40                                                   # a class name at the 40-char limit
    hindi, addr, pname = "क" * 120, "घ" * 500, "म" * 120             # Name/Address/Parent name at their limits

    def filled(wb, n, start):
        wb["Classes"].append([cls, "", None, "Yes"])
        sh = wb["Students"]
        for i in range(start, start + n):
            sh.append([f"ADM{i:06d}", hindi, cls, "", "2015-06-30", "O+", "9800000001", addr, pname, str(9000000000 + i), "Parent", "Yes"])
        return wb

    # a big file previews cleanly at the ceiling (no commit — proves validation scales and stays correct)
    big = filled(book(c.get("/data/template", headers=h).content), 4000, 100000)
    r = upload(c, h, to_bytes(big)).json()
    assert r["ok"], r.get("errors", [])[:5]
    assert next(s["add"] for s in r["sheets"] if s["sheet"] == "Students") == 4000

    # and a smaller file imports for real, end to end, with those max-length Hindi values
    small = filled(book(c.get("/data/template", headers=h).content), 15, 1)
    r2 = upload(c, h, to_bytes(small), confirm=True).json()
    assert r2["ok"] and r2["saved"], r2.get("errors")
    assert "ADM000001" in {u["login_id"] for u in c.get("/users?role=student", headers=h).json()}
