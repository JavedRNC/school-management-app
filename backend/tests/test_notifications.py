"""F47: attendance → parent notifications (in-app history + push) and the notifications inbox."""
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
from app.util import today  # noqa: E402


@pytest.fixture(scope="module")
def c():
    from sqlalchemy import MetaData
    from app.db import engine
    md = MetaData(); md.reflect(bind=engine); md.drop_all(bind=engine)
    with TestClient(app) as client:
        h = login(client, "principal")
        client.put("/school/settings", json={"working_days": [0, 1, 2, 3, 4, 5, 6]}, headers=h)
        for hol in client.get("/holidays", headers=h).json():
            client.delete(f"/holidays/{hol['id']}", headers=h)
        yield client


def login(c, lid, code="DEMO01", pw="demo123"):
    r = c.post("/auth/login", json={"school_code": code, "login_id": lid, "password": pw})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}


def _class_teacher(c, class_id):
    p = login(c, "principal")
    classes = {x["id"]: x for x in c.get("/classes", headers=p).json()}
    ct_id = classes[class_id]["class_teacher_id"]
    t = next(u for u in c.get("/users", params={"role": "teacher"}, headers=p).json() if u["id"] == ct_id)
    return login(c, t["login_id"])


def _mine(inbox, kid_id):
    return [x for x in inbox["items"] if x["data"].get("student_id") == kid_id]


@pytest.mark.tc("TC-B-167", "Attendance notifies the parent on save")
@pytest.mark.smoke
@pytest.mark.regression
def test_attendance_parent_notification(c):
    par = login(c, "9876500001")
    kid = c.get("/me/children", headers=par).json()[0]
    th = _class_teacher(c, kid["class_id"])
    d = today().isoformat()
    sheet = c.get("/attendance", params={"class_id": kid["class_id"], "day": d}, headers=th).json()

    # first save: mark THIS child absent, the rest present
    recs = [{"student_id": x["student_id"], "present": x["student_id"] != kid["id"]} for x in sheet["rows"]]
    assert c.post("/attendance", json={"class_id": kid["class_id"], "date": d, "records": recs}, headers=th).status_code == 200

    inbox = c.get("/notifications", headers=par).json()
    mine = _mine(inbox, kid["id"])
    assert inbox["unread"] >= 1 and mine, "parent should have an attendance notification"
    top = mine[0]
    assert top["kind"] == "attendance" and "absent" in top["body"].lower()
    assert top["data"]["present"] is False and top["read"] is False
    first_id = top["id"]

    # re-save with NO change → no new notification (changed-only default)
    assert c.post("/attendance", json={"class_id": kid["class_id"], "date": d, "records": recs}, headers=th).status_code == 200
    assert _mine(c.get("/notifications", headers=par).json(), kid["id"])[0]["id"] == first_id

    # flip the child to PRESENT → a fresh notification
    recs2 = [{"student_id": x["student_id"], "present": True} for x in sheet["rows"]]
    assert c.post("/attendance", json={"class_id": kid["class_id"], "date": d, "records": recs2}, headers=th).status_code == 200
    top2 = _mine(c.get("/notifications", headers=par).json(), kid["id"])[0]
    assert top2["id"] != first_id and top2["data"]["present"] is True and "present" in top2["body"].lower()


@pytest.mark.tc("TC-B-168", "Notifications inbox: list, unread, mark read")
@pytest.mark.regression
def test_notifications_inbox(c):
    par = login(c, "9876500002")
    kid = c.get("/me/children", headers=par).json()[0]
    th = _class_teacher(c, kid["class_id"])
    d = today().isoformat()
    sheet = c.get("/attendance", params={"class_id": kid["class_id"], "day": d}, headers=th).json()
    cur = next(x for x in sheet["rows"] if x["student_id"] == kid["id"])["present"]
    flip = not cur if cur is not None else False          # force a real change so a notification is generated
    recs = [{"student_id": x["student_id"], "present": flip if x["student_id"] == kid["id"] else True} for x in sheet["rows"]]
    assert c.post("/attendance", json={"class_id": kid["class_id"], "date": d, "records": recs}, headers=th).status_code == 200

    box = c.get("/notifications", headers=par).json()
    assert set(box) == {"unread", "items"} and box["unread"] >= 1
    item = box["items"][0]
    assert set(item) >= {"id", "kind", "title", "body", "data", "created_at", "read"}

    # mark one specific id read → unread drops by one
    before = box["unread"]
    assert c.post("/notifications/read", json={"ids": [item["id"]]}, headers=par).status_code == 200
    assert c.get("/notifications", headers=par).json()["unread"] == before - 1

    # mark all read → zero
    assert c.post("/notifications/read", json={}, headers=par).status_code == 200
    assert c.get("/notifications", headers=par).json()["unread"] == 0

    # a parent never sees another parent's notifications
    other = login(c, "9876500001")
    assert all(it["id"] != item["id"] for it in c.get("/notifications", headers=other).json()["items"])
