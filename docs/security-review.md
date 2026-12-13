# Prangan security review — code audit (10 Dec 2026)

Authorized source-code security review of the owner's own application, scoped to the **web portal** (`portal/`,
React + Vite + TS) and the **FastAPI backend it talks to** (`backend/app/`). Nothing was run against a live server;
all findings are from the source. This is a fresh, independent pass that re-verifies the earlier hardening recorded
in the previous version of this file (0 Critical / 3 High / 7 Moderate, all fixed in code). Those earlier fixes were
confirmed still in place (see "Re-verified sound" below); they are **not** re-reported here.

## Summary

| ID | Title | Severity | Location |
|---|---|---|---|
| SEC-001 | Backup-trigger secret accepted in URL query string + non-constant-time comparison | Low | `backend/app/routers/backups.py:16,20` |
| SEC-002 | Banner `image_url` allows any external HTTPS host rendered to every user (viewer-IP tracking) | Low | `backend/app/routers/comms.py:46`, `comms.py:27` | 
| SEC-003 | Rate limiting / XFF trust assumes one instance behind a specific proxy | Info / Needs verification | `backend/app/ratelimit.py:26-47` |

**Counts:** Critical 0 · High 0 · Medium 0 · Low 2 · Info 1.

No broken multi-tenant isolation, IDOR, injection, auth bypass, mass-assignment, or secret exposure was found in the
reviewed scope. The access-control model is applied consistently and is the main reason the severity ceiling is Low.

## Remediation status (applied 10 Dec 2026)

| ID | Status | Note |
|---|---|---|
| SEC-001 | ✅ Fixed | `/ops/backup/run` now accepts the key **only** in the `X-Backup-Key` header (query `?key=` removed) and compares it with `hmac.compare_digest` (constant-time). The live Cloudflare Worker already sends the header, so no scheduler change is needed. Test added: a query-string key is now rejected (403). |
| SEC-002 | ⏳ Flagged for decision | Fix (host allow-list / first-party R2 hosting for banner images) changes manager-facing behaviour and needs the mobile app's image rendering verified first, so it was **not** auto-applied. Recommended for the next round. |
| SEC-003 | ℹ️ Deployment note | No code change. In-process rate-limit counters + `X-Forwarded-For` trust are correct only behind the current single Render edge; move to Redis and re-verify XFF before scaling horizontally. |

**Also fixed in this round (consistency bug, not a security finding):** the web portal's staff check-in distance validation still required **50–1000 m**, while F49 lowered the app/backend floor to **5 m** (`backend/.../staff_attendance.py`, `dataimport.py`). The portal (`portal/src/school/Staff.tsx`) and its e2e test now use **5–1000 m** to match.

---

## SEC-001 — Backup-trigger secret in URL query string + non-constant-time comparison

- **Severity:** Low
- **Location:** `backend/app/routers/backups.py:16` (accepts `key` as a query parameter) and `backups.py:20`
  (`(x_backup_key or key) != secret`).
- **Description.** `/ops/backup/run` is unauthenticated-by-login and guarded only by `BACKUP_TRIGGER_KEY`. The key may
  be supplied either as an `X-Backup-Key` header (good) or as a `?key=` query-string parameter (`backups.py:16`).
  Secrets in URLs commonly end up in reverse-proxy / platform access logs, browser history, and `Referer` headers — the
  router's own sibling (`onboarding.py:210`) deliberately uses POST bodies "so neither value ends up in server or proxy
  logs," but the backup key has no such protection. Separately, the comparison at `backups.py:20` uses Python `!=`,
  which short-circuits and is not constant-time, so it leaks a byte-wise timing signal about the secret.
- **Exploit scenario.** An operator (or a logging/observability integration) with read access to Render/Cloudflare
  access logs recovers `BACKUP_TRIGGER_KEY` from a logged request URL and can then fire backup runs at will (repeated
  runs consume CPU/memory and R2 storage/egress — a minor denial-of-service / cost vector; it does not expose school
  data, since output goes only to the owner's private R2 bucket). The timing side-channel is realistic only for an
  on-path attacker and is largely theoretical here, but is trivial to remove.
- **Fix.**

```python
# backend/app/routers/backups.py
import hmac
import os

from fastapi import APIRouter, Depends, Header, HTTPException, Query
# ...

@router.post("/backup/run")
def backup_run(what: str = Query("all", pattern="^(all|schools|db|database)$"),
               x_backup_key: str | None = Header(None), db: Session = Depends(get_db)):
    secret = os.getenv("BACKUP_TRIGGER_KEY")
    provided = x_backup_key or ""
    if not secret or not hmac.compare_digest(provided, secret):
        raise HTTPException(403, "Forbidden")
    ...
```

Drop the `key` query parameter entirely (header only). If a query parameter must stay for the scheduler, keep it but
still compare with `hmac.compare_digest`, and document that the header is strongly preferred. Update the scheduler
(cron-job.org / Worker) to send the header.

---

## SEC-002 — Banner `image_url` accepts any external HTTPS host rendered to every school user

- **Severity:** Low (privacy / tracking)
- **Location:** `backend/app/routers/comms.py:46` (only validates `startswith("https://")`), model field
  `comms.py:27` (`image_url: str`), rendered to recipients via `/banners/active` (`comms.py:70-80`).
- **Description.** A banner's `image_url` is validated only to start with `https://`; there is no host allow-list. The
  URL is stored and handed to clients that display it as a remote image to every targeted user. A remote `<img>` leaks
  each viewer's IP address, User-Agent and approximate view-time to whatever host the URL points at. In the **portal**
  this is blunted by the strict CSP (`img-src 'self' data: blob:` in `portal/index.html`), which blocks third-party
  image loads — so the portal is largely safe. The **mobile app** has no such CSP and will fetch the remote image.
  The author is a school manager (`require_area("notices", "edit")`), so this is an insider/abuse-of-trust vector, not
  an anonymous one — hence Low. **Needs verification** of how the mobile app renders `image_url`.
- **Exploit scenario.** A coordinator/VP sets a banner image to `https://attacker.example/pixel.png`; when parents and
  students open the app, the attacker's server logs their IPs and devices — a covert audience-tracking / deanonymization
  primitive aimed at that school's families. No server-side fetch occurs, so this is not SSRF.
- **Fix.** Prefer first-party hosting (upload to R2 and store only the bucket URL). If external URLs must be allowed,
  restrict to an allow-list of trusted hosts:

```python
from urllib.parse import urlparse
ALLOWED_IMAGE_HOSTS = {"<your-r2-public-host>", "i.imgur.com"}  # tune to policy

def _clean_banner(body: BannerIn, allow_images: bool) -> dict:
    ...
    if body.image_url:
        u = urlparse(body.image_url)
        if u.scheme != "https" or u.hostname not in ALLOWED_IMAGE_HOSTS:
            raise HTTPException(400, "Image link must be hosted on an approved site")
    ...
```

Independently, ensure the mobile client does not leak referrers when loading banner images.

---

## SEC-003 — Rate limiting and forwarded-IP trust (informational / needs verification)

- **Severity:** Informational / Needs verification
- **Location:** `backend/app/ratelimit.py:26-47` (`client_ip`), used by login (`routers/auth.py:32-54`) and the public
  onboarding form.
- **Description.** The limiter is in-process (`_hits` dict, `ratelimit.py:13`), so counters reset on restart and are
  per-instance; if the API is ever scaled beyond one web instance, per-IP/per-account login throttles become weaker.
  This is already documented and accepted in the prior review. The forwarded-IP logic (`ratelimit.py:41-42`) trusts the
  **last** `X-Forwarded-For` entry on the assumption that Render appends the real client IP on the right. That assumption
  is correct for Render's current edge behavior but is deployment-specific: if the app is ever placed behind a proxy
  that appends differently (or no proxy), the per-IP login/onboarding limits could be bypassed by a forged
  `X-Forwarded-For`. **Needs verification** against the actual production proxy chain, and re-verification if hosting
  changes.
- **Fix / action.** No code change required today. Keep a deployment note that `client_ip` assumes "Render edge appends
  the client IP as the rightmost XFF entry," and move to a shared store (Redis) for counters before scaling to multiple
  instances. The `TRUST_CF_HEADER` / `TRUST_PROXY_HEADERS` switches already make the trust model explicit.

---

## Re-verified sound (no action needed)

These were checked in this pass and hold up:

- **Multi-tenant isolation / IDOR.** Every object lookup by id in the scoped routers goes through `deps.owned()`
  (`deps.py:16`) or an explicit `obj.school_id != user.school_id` check — confirmed across fees, payroll, leaves,
  transport, staff attendance, academics (exams/marks/posts), comms (banners/polls), student-access, settings/archive,
  and school/users. Poll responses are gated to the caller's own eligible `(user_id, student_id)` pairs
  (`comms.py:272`); parents resolve only to their linked children (`deps.resolve_student`, `deps.children`).
- **AuthN / JWT.** HS256 with a fixed algorithm list on decode (`auth.py:144`), secret required ≥32 chars and the public
  default rejected / replaced by a generated secret (`auth.py:16-51`), per-use key derivation (`auth.py:28`), password
  stamp invalidates all sessions on password change (`auth.py:89-103,150`), bcrypt with a 72-byte guard
  (`auth.py:61-80`), layered login lockout with a generic message and dummy-hash timing equalization (`auth.py:51`,
  `routers/auth.py:25-68`). No default admin password (`seed.py:47-77`, prior H2).
- **Mass assignment / escalation.** `UserCreate` / `UserUpdate` (`schemas.py:53-85`) expose no `role`, `school_id`,
  `active`-to-admin, or `is_admin` field; role creation is gated by `_validate_role` (`school.py:182`), which blocks
  creating/altering admin and principal and gates VP/coordinator behind the principal + `extra_roles` module. Per-row
  `role` is stripped in bulk import (`school.py:276`). Platform-admin "support access" is principal-only and the
  requested `hours` is clamped server-side to 1..72 (`settings.py:62-66`), so the consent window cannot be opened
  indefinitely; plan/subscription changes are admin-only, with no school-side mutation of
  `plan_id`/`max_students`/`is_free`.
- **Injection.** No raw SQL / `text()` / string-formatted queries; all queries use SQLAlchemy parameters. LIKE
  wildcards escaped in the portal school search (`portal.py:32-45`). The only `subprocess` use (`dataimport.py:135-143`)
  runs a fixed module with the upload passed on stdin (no shell, no user-controlled argv), as a memory-limited import
  probe.
- **SSRF / outbound.** Outbound URLs (`appversion.py:21-27`, `push.py`) are built only from environment variables, not
  user input. The R2 backup endpoint is derived from env config; object keys are school codes, no path traversal.
- **CORS / headers / cookies.** CORS origins are an explicit per-environment allow-list with `allow_credentials=False`
  (`main.py:56-59,152-154`); no tokens in cookies (bearer header only). Security headers set globally
  (`main.py:166-175`): nosniff, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`, HSTS, and `Cache-Control:
  no-store` on non-public paths. Request body size caps and a concurrency gate run ahead of auth (`main.py:69-154`).
  OpenAPI/docs disabled in prod (`main.py:49-51`).
- **Frontend.** Session token in `sessionStorage` (not `localStorage`), `credentials: 'omit'`, `referrerPolicy:
  'no-referrer'` (`portal/src/api.ts`); strict CSP with `script-src 'self'` and `object-src 'none'`
  (`portal/index.html`); no `dangerouslySetInnerHTML`/`innerHTML`; no secrets in the bundle (`VITE_*` are only the API
  URL and env name). Error messages avoid echoing request bodies (`main.py:159-163`).

## Not covered

Live deployments, R2/Render/Firebase configuration, PostgreSQL-specific behavior, and the native mobile app internals
(only its interaction with these endpoints was reasoned about — see SEC-003).

---

## Follow-up check — 12 Dec 2026 (with F53)

No new pentest cycle was run this round because there was no new attack surface to examine. Since the 10 Dec
pass above, **no backend/server code changed** — `git diff` of `backend/app/` between that review's commit and HEAD is
empty. The only non-test changes are client-side in the mobile app:

- Add/edit person forms now show a **validation toast** naming the failing field (full name, admission no., class,
  email, date-of-birth format, or the temporary-password rule). The messages name *field types*, not any entered
  value, password or secret — no information disclosure.
- The principal Notices button label changed to a generic "Add new" and `PostComposer` gained a `defaultKind` prop —
  presentation only.

These add no endpoints, touch no authentication, token or session logic, and change no data-access or tenant-isolation
path. The SEC-001/002/003 findings and all "Re-verified sound" items above therefore stand unchanged for this cycle.

---

# Prangan security review — pain-point batch (13 Dec 2026)

Authorized follow-up pass scoped to the code changed in the 13 Dec pain-point batch (bug fixes + enhancements).
Nothing was run against a live server. This pass re-verifies the earlier audit still holds and reviews the new
attack surface. **No new Critical/High/Medium/Low findings.**

## New/changed surface reviewed

- **`POST /classes/bulk`** (`backend/app/routers/school.py`) — new write endpoint.
  - **AuthZ:** gated by `require_area("classes", "edit")`, identical to the single `POST /classes`. A teacher
    (no classes-edit), student, or parent is rejected (403) and an anonymous caller is rejected (401) — covered by
    a regression assertion in TC-B-174.
  - **Tenant isolation:** `school_id` is taken from the authenticated user; the duplicate-name lookup is scoped to
    `user.school_id`. No cross-tenant read or write.
  - **Injection:** names are bound through the SQLAlchemy ORM; no string-built SQL.
  - **Bounds / DoS:** the `names` list is capped at 200 items (Pydantic), each name is truncated to 40 chars
    server-side, duplicates/blanks are dropped, and at most 150 classes can exist per school (cap enforced before
    insert). Oversized request bodies are already rejected by the global body-size middleware before the handler
    runs, so an over-long element cannot be used to exhaust memory.
  - **Mass assignment:** only `name` is set from input; `school_id`/`class_teacher_id` come from the server.
  - **Residual (negligible):** like the existing single-create, the cap check is not transactional, so two
    concurrent bulk calls could in theory overshoot 150 by a few rows. No security impact; acceptable.

- **School login-number retirement** (`public.py`, `admin.py`, `schemas.py`) — a *reduction* in surface: the
  `/public/schools/search` endpoint no longer accepts a numeric query or returns the `number` field (now returns
  only `{code, name}`), and the admin create/update schemas no longer accept `number` (extra field ignored, no
  mass-assignment). Rate limiting on the public search is unchanged. Net effect: slightly less information exposed.

- **Mobile-only changes** (foreground notification poll, DateField, MoreTabBar, toast host) — client-side only; the
  only server endpoint touched is the already-authenticated `GET /notifications` (scoped to `current_user`). No new
  server surface, and the toast only renders data the signed-in user is already authorized to see.

## Re-verified sound

The prior findings (SEC-001 fixed; SEC-002 flagged; SEC-003 deployment note) are unchanged by this batch, and the
consistent access-control model (per-area role checks, tenant scoping by `school_id`, bearer-only auth) remains the
reason the severity ceiling stays Low.

**Counts this cycle:** Critical 0 · High 0 · Medium 0 · Low 0 · Info 0. Cycle closed — no issues to fix.
