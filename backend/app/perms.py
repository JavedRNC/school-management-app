"""Permission areas (F24) and subscription modules (F26)."""
from .models import Role

# ---------------------------------------------------------------- areas
AREAS = {
    "insights": "Dashboard & analytics",
    "people": "Students, teachers & parents",
    "classes": "Classes, subjects, teachers & timetable",
    "attendance": "Attendance",
    "exams": "Exams & marks",
    "notices": "Notices & homework",
    "calendar": "School calendar",
    "leaves": "Leave requests",
    "staff_attendance": "Staff attendance",
    "transport": "Transport",
    "fees": "Fees, payments & receipts",
    "payroll": "Staff payroll & payslips",
    "settings": "School settings, privacy & plan",
}
LEVELS = ("none", "view", "edit")
RANK = {"none": 0, "view": 1, "edit": 2}

DEFAULT_PERMISSIONS: dict[Role, dict[str, str]] = {
    Role.vice_principal: {"insights": "view", "people": "edit", "classes": "edit", "attendance": "edit",
                          "exams": "edit", "notices": "edit", "calendar": "edit", "settings": "view",
                          "leaves": "edit", "staff_attendance": "view", "transport": "edit", "fees": "view"},
    Role.coordinator: {"insights": "view", "people": "view", "classes": "view", "attendance": "edit",
                       "exams": "edit", "notices": "edit", "calendar": "view", "settings": "none",
                       "leaves": "view", "staff_attendance": "none", "transport": "view", "fees": "none"},
    # Accountant: finance only by default. The principal can grant more areas per accountant.
    Role.accountant: {"fees": "edit", "payroll": "edit"},
}


def clean_permissions(perms: dict | None, role: Role) -> dict[str, str]:
    base = dict(DEFAULT_PERMISSIONS.get(role, {}))
    for k, v in (perms or {}).items():
        if k in AREAS and v in LEVELS:
            base[k] = v
    return base


def level_of(user, area: str) -> str:
    if user.role == Role.principal:
        return "edit"
    if user.role in (Role.vice_principal, Role.coordinator, Role.accountant):
        return clean_permissions(user.permissions, user.role).get(area, "none")
    return "none"


# ---------------------------------------------------------------- modules
MODULES = {
    "core": "Core (logins, classes, timetable, attendance, marks, notices, calendar)",
    "communication": "Communication (image banners, consent forms & polls, notifications)",
    "leaves": "Leaves (teacher & student)",
    "fees": "Fees, receipts & UPI payments",
    "payments": "Online payments",
    "transport": "Transport",
    "staff_attendance": "Staff attendance (GPS)",
    "payroll": "Staff payroll & payslips",
    "id_cards": "ID cards",
    "admissions": "Admissions & enquiries",
    "gallery": "Photo gallery",
    "extra_roles": "Vice Principal, Coordinator & Accountant roles",
}

# Modules that exist in the data model but are not built yet. They stay valid keys (stored plans and schools may name
# them) but are left out of every list shown to people: plan cards, "Features in your plan", the Admin plan form.
UNRELEASED = {"payments", "id_cards", "admissions", "gallery"}
SHOWN_MODULES = {k: v for k, v in MODULES.items() if k not in UNRELEASED}

BASIC_MODULES = ["core", "communication", "leaves"]
PRO_MODULES = ["core", "communication", "leaves", "fees", "transport", "staff_attendance", "extra_roles"]

DEFAULT_PLANS = [
    # name, modules, ₹/student/month, minimum ₹/month — these match the three plans on the Prangan website (Dec 30).
    # Parent attendance alerts are part of core (never module-gated), so Basic delivers them.
    # Vice Principal, Coordinator & Accountant (extra_roles) start at Pro; Premium adds payroll and unlocks every module.
    # No minimum bill (Javed, 30 Dec).
    ("Basic", BASIC_MODULES, 50, 0),
    ("Pro", PRO_MODULES, 80, 0),
    ("Premium", list(MODULES), 100, 0),
]
