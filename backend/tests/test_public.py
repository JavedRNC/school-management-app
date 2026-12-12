"""Website: schools that opt in + aggregate stats. Nothing personal leaves the API."""
import os
import tempfile

if not os.getenv("TEST_DATABASE_URL") and "DATABASE_URL" not in os.environ:
    os.environ["DATABASE_URL"] = f"sqlite:///{tempfile.NamedTemporaryFile(suffix='.db', delete=False).name}"
elif os.getenv("TEST_DATABASE_URL"):
    os.environ["DATABASE_URL"] = os.environ["TEST_DATABASE_URL"]
os.environ["SEED_DEMO"] = "1"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

import app.routers.public as pub  # noqa: E402
from app.main import app  # noqa: E402


@pytest.fixture(scope="module")
def c():
    from sqlalchemy import MetaData

    from app.db import engine

    md = MetaData()
    md.reflect(bind=engine)
    md.drop_all(bind=engine)
    with TestClient(app) as client:
        yield client


def tok(c, code, lid, pw="demo123"):
    return {"Authorization": "Bearer " + c.post("/auth/login", json={"school_code": code, "login_id": lid, "password": pw}).json()["token"]}


@pytest.mark.tc("TC-B-060", "Public listing and privacy")
@pytest.mark.regression
def test_public_listing_and_privacy(c):
    pub._cache["data"] = None
    d = c.get("/public/schools").json()
    names = {s["name"]: s for s in d["schools"]}
    assert "Green Valley Public School" in names and names["Green Valley Public School"]["demo"] is True
    gv = names["Green Valley Public School"]
    assert gv["city"] == "Ranchi" and gv["crest"]["initials"] == "GV" and gv["crest"]["color"].startswith("#")
    assert set(gv) == {"name", "city", "board", "demo", "since", "crest"}                 # no codes, ids or people
    assert d["stats"] == {"schools": 0, "students": 0, "teachers": 0, "parents": 0}      # demo schools aren't counted
    # principal hides the school; teachers can't change it
    assert c.put("/school/showcase", json={"show": False}, headers=tok(c, "DEMO01", "T001")).status_code == 403
    r = c.put("/school/showcase", json={"show": False, "city": "Ranchi"}, headers=tok(c, "DEMO01", "principal"))
    assert r.status_code == 200 and r.json()["show"] is False
    assert "Green Valley Public School" not in {s["name"] for s in c.get("/public/schools").json()["schools"]}
    c.put("/school/showcase", json={"show": True, "city": "Ranchi, Jharkhand"}, headers=tok(c, "DEMO01", "principal"))
    assert any(s["city"] == "Ranchi, Jharkhand" for s in c.get("/public/schools").json()["schools"])


@pytest.mark.tc("TC-B-165", "School login search")
@pytest.mark.smoke
@pytest.mark.regression
def test_school_search(c):
    def s(q):
        r = c.get("/public/schools/search", params={"q": q})
        assert r.status_code == 200, r.text
        return r.json()

    assert s("gr") == []                                               # under 3 characters → no search
    byname = s("green")                                                # name substring
    gv = next(x for x in byname if x["name"] == "Green Valley Public School")
    assert gv["code"] == "DEMO01"
    assert all(set(x) == {"code", "name"} for x in byname)             # nothing else leaks (no id, number, address…)
    assert {x["code"] for x in s("demo")} == {"DEMO01", "DEMO02"}      # code prefix matches both demo schools
    assert s("101") == []                                              # the internal login number is no longer searchable
    assert s("10") == []                                               # still needs 3 characters
    assert s("zzzzz") == []                                            # no match
    # injection-safety: a SQL payload is treated as a literal search term and never runs
    assert s("' OR '1'='1") == []
    assert s("x'; DROP TABLE schools; --") == []
    assert len(s("green")) == 1                                        # the table is intact after the DROP attempt
    assert s("9" * 30) == []                                           # an over-long number can't overflow the query


@pytest.mark.tc("TC-B-061", "Initials")
@pytest.mark.regression
def test_initials():
    assert pub.initials("Green Valley Public School") == "GV"
    assert pub.initials("St. Xavier's School") == "SX"
    assert pub.initials("Kendriya Vidyalaya") == "K"
