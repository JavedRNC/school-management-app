"""Schema versioning.

v1 = single-school demo (Nov 2026, before multi-school).
v2 = multi-school (Phase 1). v3 = Phase 2 new tables (additive). Upgrading from v1 resets the database: it only ever held demo data.
Future versions must migrate data in place (add steps below); never drop real data.
"""
import logging
import os

from sqlalchemy import MetaData, inspect, select, text

from .db import Base, SessionLocal, engine
from .models import Meta

SCHEMA_VERSION = 20  # v3 Phase 2, v4 fees, v5 bell, v6 snapshots, v7 app version, v8 showcase, v9 portal+onboarding+push, v10 payroll, v11 student edit access, v12 school login number, v13 in-app notifications, v14 align default plans to the website, v15 posts.expires_on, v16 school_prefs.biometric_source + staff_devices, v17 biometric_stations + biometric_enrolments, v18 schools.logo_url + users.photo_url, v19 web_push_subscriptions table (created by create_all), v20 new plan prices and modules (all additive)
log = logging.getLogger("migrate")


def _current_version() -> int:
    insp = inspect(engine)
    tables = set(insp.get_table_names())
    if not tables:
        return 0
    if "meta" not in tables:
        return 1  # legacy single-school schema
    with SessionLocal() as db:
        row = db.scalar(select(Meta).where(Meta.key == "schema_version"))
        return int(row.value) if row else 1


def _add_module_to_top_plan(db, module: str) -> None:
    """A module added after a database was created is not in its stored plans. Give it to every plan that already has
    all the other modules; if the plans were trimmed and none does, to the one plan with the most modules.
    Smaller plans and schools with hand-picked modules stay as set (the Admin can tick the module for them)."""
    from .models import Plan
    from .perms import MODULES

    others = set(MODULES) - {module}
    plans = list(db.scalars(select(Plan)))
    if any(module in (p.modules or []) for p in plans):
        return
    top = [p for p in plans if others <= set(p.modules or [])]
    if not top and plans:
        top = [max(plans, key=lambda p: (len(p.modules or []), -p.id))]
    for p in top:
        p.modules = list(p.modules or []) + [module]
    log.warning("Module %s added to plan(s): %s", module, ", ".join(p.name for p in top) or "none (there are no plans)")


def _align_default_plans(db) -> None:
    """v14: bring the three seeded default plans into line with the Prangan website — rename Standard→Pro and set
    prices (Basic ₹15, Pro ₹25, Premium ₹40). Only plans still at their ORIGINAL placeholder definition are touched:
    any plan the Admin has edited (different modules, or a non-zero price/minimum) is left exactly as set, so a live
    school's billing never changes unexpectedly. Idempotent — a plan already at a non-zero price fails the check."""
    from .models import Plan
    from .perms import MODULES

    def untouched(p, mods) -> bool:
        return set(p.modules or []) == set(mods) and not (p.price_per_student or 0) and not (p.min_monthly or 0)

    by_name = {p.name: p for p in db.scalars(select(Plan))}
    old_standard = ["core", "communication", "leaves", "fees", "extra_roles"]
    new_pro = ["core", "extra_roles", "communication", "leaves", "fees", "payments", "transport", "staff_attendance", "payroll", "admissions"]
    changed = []

    std = by_name.get("Standard")                      # keep the same row/id so schools stay assigned
    if std and "Pro" not in by_name and untouched(std, old_standard):
        std.name, std.modules, std.price_per_student = "Pro", list(new_pro), 25
        changed.append("Standard→Pro ₹25")
    basic = by_name.get("Basic")
    if basic and untouched(basic, ["core"]):
        basic.price_per_student = 15
        changed.append("Basic ₹15")
    prem = by_name.get("Premium")
    if prem and untouched(prem, list(MODULES)):
        prem.price_per_student = 40
        changed.append("Premium ₹40")
    if changed:
        log.warning("Default plans aligned with website: %s", ", ".join(changed))


def _reprice_default_plans(db) -> None:
    """v20 (30 Dec, Javed's decision): the three default plans get the new modules and prices — Basic ₹50, Pro ₹80,
    Premium ₹100 per student a month. Unlike v14 this applies even if the Admin edited the plan, because the new prices
    are meant for every school on these plans. The plan's minimum bill is left as it is. Plans with any other name (made
    by the Admin) and a school's own hand-set price or modules are left as they are. Runs once, on the upgrade to v20."""
    from .models import Plan
    from .perms import DEFAULT_PLANS

    by_name = {p.name: p for p in db.scalars(select(Plan))}
    changed = []
    for name, mods, pps, _minimum in DEFAULT_PLANS:
        p = by_name.get(name)
        if p:
            p.modules, p.price_per_student = list(mods), pps
            changed.append(f"{name} ₹{pps:g}")
    if changed:
        log.warning("Default plans repriced: %s", ", ".join(changed))


def _ensure_school_number() -> None:
    """v12: schools.number — an admin-assignable unique login number. The column is added only if missing (this is the
    project's first in-place column add), a unique index is ensured, and existing rows are backfilled with a unique
    >=3-digit number. Idempotent: safe to run on a fresh database (where create_all already made the column) and on reruns."""
    insp = inspect(engine)
    if "schools" not in insp.get_table_names():
        return
    cols = {c["name"] for c in insp.get_columns("schools")}
    with engine.begin() as conn:
        if "number" not in cols:
            conn.execute(text("ALTER TABLE schools ADD COLUMN number INTEGER"))
        # NULLs are distinct in a unique index on both SQLite and Postgres, so creating it before backfill is safe.
        conn.execute(text("CREATE UNIQUE INDEX IF NOT EXISTS ix_schools_number ON schools (number)"))
    with SessionLocal() as db:
        from .models import School
        rows = list(db.scalars(select(School).order_by(School.id)))
        taken = {s.number for s in rows if s.number is not None}
        filled = 0
        for s in rows:
            if s.number is not None:
                continue
            cand = 100 + s.id
            while cand in taken:
                cand += 1
            s.number = cand
            taken.add(cand)
            filled += 1
        if filled:
            db.commit()
            log.warning("Backfilled login numbers for %d school(s)", filled)


def _ensure_post_expires_on() -> None:
    """v15: posts.expires_on — optional expiry date; posts are auto-archived the day after it. Added only if missing
    (metadata-only nullable column on Postgres and SQLite); idempotent on a fresh DB (create_all made it) and on reruns."""
    insp = inspect(engine)
    if "posts" not in insp.get_table_names():
        return
    cols = {c["name"] for c in insp.get_columns("posts")}
    if "expires_on" not in cols:
        with engine.begin() as conn:
            conn.execute(text("ALTER TABLE posts ADD COLUMN expires_on DATE"))


def _ensure_prefs_biometric() -> None:
    """v16: school_prefs.biometric_source — school-wide biometric attendance source (off|phone|scanner). Added only if
    missing (metadata-only column with a default on Postgres and SQLite); idempotent on a fresh DB and on reruns. The
    staff_devices table itself is created by create_all, so only this column needs an in-place add."""
    insp = inspect(engine)
    if "school_prefs" not in insp.get_table_names():
        return
    cols = {c["name"] for c in insp.get_columns("school_prefs")}
    if "biometric_source" not in cols:
        with engine.begin() as conn:
            conn.execute(text("ALTER TABLE school_prefs ADD COLUMN biometric_source VARCHAR(10) DEFAULT 'off' NOT NULL"))


def _ensure_image_columns() -> None:
    """v18: schools.logo_url + users.photo_url — uploaded image paths (school logo, profile photo). Added only if
    missing (metadata-only column with a '' default on Postgres and SQLite); idempotent on a fresh DB and on reruns."""
    insp = inspect(engine)
    names = insp.get_table_names()
    if "schools" in names and "logo_url" not in {c["name"] for c in insp.get_columns("schools")}:
        with engine.begin() as conn:
            conn.execute(text("ALTER TABLE schools ADD COLUMN logo_url VARCHAR(500) DEFAULT '' NOT NULL"))
    if "users" in names and "photo_url" not in {c["name"] for c in insp.get_columns("users")}:
        with engine.begin() as conn:
            conn.execute(text("ALTER TABLE users ADD COLUMN photo_url VARCHAR(500) DEFAULT '' NOT NULL"))


def migrate() -> None:
    v = _current_version()
    if v == 1:
        # Wiping is OFF unless explicitly switched on, and even then only for the real first-version schema:
        # a database that merely lost its version row (partial restore, wrong DATABASE_URL) is never dropped.
        tables = set(inspect(engine).get_table_names())
        if os.getenv("ALLOW_SCHEMA_RESET", "0") != "1":
            raise RuntimeError("The database has tables but no Prangan schema version. Refusing to touch it. "
                               "Check DATABASE_URL, or restore the 'meta' table. (ALLOW_SCHEMA_RESET=1 resets a first-version demo database.)")
        if "meta" in tables or tables & {"plans", "audit_logs", "school_settings", "onboarding_requests", "fee_configs"}:
            raise RuntimeError("This is not a first-version database (it has current Prangan tables) — refusing to reset it.")
        log.warning("Legacy demo schema found → resetting database for multi-school (v2)")
        md = MetaData()
        md.reflect(bind=engine)
        md.drop_all(bind=engine)
        v = 0
    Base.metadata.create_all(engine)
    # create_all adds new indexes only on fresh databases; add the retention/inbox index to existing ones too.
    with engine.begin() as conn:
        conn.exec_driver_sql(
            "CREATE INDEX IF NOT EXISTS ix_notifications_user_created ON notifications (user_id, created_at)")
    if v < SCHEMA_VERSION:
        if v == 0 or v >= 2:
            # Add-column steps must run BEFORE any step that issues an ORM select of School/User: the ORM model already
            # has every current column, so e.g. _ensure_school_number's select(School) emits "schools.logo_url" and fails
            # if that column has not been added yet. So _ensure_image_columns (adds schools.logo_url, users.photo_url)
            # runs first, before _ensure_school_number backfills via select(School).
            _ensure_image_columns()    # v18: add schools.logo_url + users.photo_url (skips cleanly if already present)
            _ensure_school_number()   # v12: add + backfill schools.number (skips cleanly if already present)
            _ensure_post_expires_on()  # v15: add posts.expires_on (skips cleanly if already present)
            _ensure_prefs_biometric()  # v16: add school_prefs.biometric_source (skips cleanly if already present)
        with SessionLocal() as db:
            if 0 < v < 10:
                _add_module_to_top_plan(db, "payroll")
            if 0 < v < 14:
                _align_default_plans(db)   # rename Standard→Pro and set prices on untouched default plans
            if 0 < v < 20:
                _reprice_default_plans(db)  # v20: new modules and prices on Basic / Pro / Premium
            row = db.get(Meta, "schema_version")
            if row:
                row.value = str(SCHEMA_VERSION)
            else:
                db.add(Meta(key="schema_version", value=str(SCHEMA_VERSION)))
            db.commit()
