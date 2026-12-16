# Prangan — database retention & optimisation plan

**Status:** IMPLEMENTED in **dry-run mode** (16 Dec 2026). The code ships safe — it reports counts and deletes
nothing until `RETENTION_DRY_RUN=false`, and the sweep never runs at all until the daily trigger is wired. Code:
`backend/app/retention.py`, endpoint `POST /ops/retention/run` (in `routers/backups.py`), index in `models.py` +
`migrate.py`, test `TC-B-175`, Postman "Retention sweep (dry-run)".

Now controlled from the **admin portal → Platform → Data cleanup** (on/off + report-only switches, live preview,
last-run). Settings persist in the `meta` table — no env flag or redeploy needed. Full guide: `docs/RETENTION.md`.

**Remaining ops step (Javed, when ready to activate):**
- Set `RETENTION_TRIGGER_KEY` on the backend (or it reuses `BACKUP_TRIGGER_KEY`) and add a daily
  `POST /ops/retention/run` (header `X-Retention-Key: <key>`) to the scheduler, right after the backup. The
  on/off and report-only behaviour is then driven entirely from the portal switches.

The goal: keep the DB (Neon Postgres) bounded and fast as schools accumulate a year+ of data, **without ever deleting
records that have academic, financial, or legal value.** Growth is dominated by a few high-churn tables; everything
else is reference/config and can be ignored.

---

## 1. Retention policy by table

Legend: **Prune** = delete old rows on a schedule · **Archive** = keep but move out of hot queries · **Keep** = never auto-delete.

### Tier 1 — Prune (ephemeral, high growth)
| Table | Rule (DEFAULT — adjust) | Notes |
|---|---|---|
| `notifications` | Delete **all** rows older than **60 days** (read or unread). | `created_at` already indexed. The single biggest win once notifications expand (per-recipient fan-out). Inbox only ever queries the last ~60 days anyway; a 2-month-old unread alert adds nothing. |
| `audit_logs` | Delete rows older than **18 months**. | Optional: export to cold storage (R2) before delete if a longer audit trail is ever required. |
| `onboarding_events` | Delete events whose parent request is **resolved/closed** and older than **12 months**. | Keep events for still-open requests regardless of age. |

### Tier 2 — Keep, but manage
| Table | Rule (DEFAULT — adjust) | Notes |
|---|---|---|
| `attendance` | **Keep** (no delete). Revisit cold-archiving years older than ~3 later. | Real student record; ~220 rows/student/year. Well-indexed; Postgres handles millions of indexed rows fine. |
| `staff_attendance` | **Keep** (payroll evidence). | Smaller volume. |
| `posts` (notices/homework) | Auto-archive on **expiry** (see notifications-plan.md). Expire **R2 attachments** of archived posts after **12 months**. | Row text is tiny; the real cost is attachment storage in R2. |
| `poll_responses` | Delete responses when the poll is archived **+ 6 months**. | Keep while a poll is live. |

### Tier 3 — Keep (records / legal — never auto-prune)
- **Financial:** `fee_items`, `fee_payments`, `fee_allocations`, `fee_batches`, `receipt_counters`, `subscription_payments`
  — **keep forever**. No auto-delete, ever.
- **Academic:** `marks`, `exams` — student records, keep.

### Tier 4 — Reference / config (tiny or already handled)
`plans, schools, users, parent_links, classes, subjects, assignments, timetable, holidays, meta, school_prefs,
banners, polls, vehicles, routes, stops, student_transport, fee_config, bell_schedules, app_version,
school_showcase, school_details, onboarding_requests` — low growth, no policy needed.
`data_snapshots` — **already pruned** (30 days + keep-last-N per school). No change.

---

## 2. The nightly maintenance job

Follows the existing backup pattern (a protected endpoint triggered by the Cloudflare Worker, since Render free tier sleeps).

- **Endpoint:** `POST /internal/retention` — protected by a trigger key in a header (mirror `BACKUP_TRIGGER_KEY` →
  e.g. `RETENTION_TRIGGER_KEY`, sent in `X-Retention-Key`, never in the query string). Returns a JSON summary of rows
  deleted per table.
- **Trigger:** add a daily call to this endpoint in the existing `prangan-keepwarm` Cloudflare Worker (right after the
  3 AM backup call), so retention runs **after** the day's off-site backup — deletes are always backed up first.
- **Safety & performance:**
  - **Batched deletes** (e.g. 5,000 rows per statement in a loop) so no long table locks on Neon.
  - All cutoffs computed from `utcnow()`; per-school sweeps iterate schools so one tenant's volume can't stall another.
  - Idempotent — safe to run twice; a missed night just catches up the next run.
  - Every run writes one `audit_logs` entry ("retention: deleted N notifications, M audit_logs, …").
- **Config:** retention windows live in settings/env with the defaults above, not hard-coded:
  `NOTIF_MAX_DAYS=60`, `AUDIT_MAX_DAYS=548`, `ONBOARDING_EVENT_DAYS=365`,
  `POLL_RESPONSE_GRACE_DAYS=180`, `POST_ATTACHMENT_DAYS=365`.

---

## 3. Indexes to add
Most hot columns are already indexed. Add composites that match the purge/inbox access patterns:
- `notifications (user_id, created_at)` — inbox query (recipient, newest first) and read-window purge.
- `notifications (created_at)` — already indexed; used by the hard-cap purge. (Confirm, keep.)
- `audit_logs (at)` — already indexed; used by purge. (Confirm, keep.)
- `poll_responses (poll_id)` — delete-by-poll (verify it exists).
No new indexes needed for Tier 3/4.

---

## 4. Test plan (same conventions as the existing suites)

### Backend (pytest → `backend/tests`, `TC-B-###`)
- Notification purge: a row dated 70 days ago is deleted (read **or** unread); a row dated 30 days ago is kept.
- Audit-log purge: a row older than 18 months is deleted; a recent one is kept.
- Onboarding-events purge: events of a **resolved** request older than 12 months go; events of an **open** request stay.
- Poll-responses purge: responses of an archived poll past the grace window go; of a live poll stay.
- **Tier 3 safety:** fee/payment/mark/exam rows are **never** deleted by the job, at any age (explicit assertion).
- **Multi-tenant:** the sweep for one school never deletes another school's rows; counts are correct.
- **Batching:** deleting 12,000 eligible rows removes exactly those and leaves the rest (loop correctness).
- **Auth:** `/internal/retention` rejects a missing/wrong `X-Retention-Key` (401/403); accepts the correct key.
- **Idempotency:** running the job twice in a row deletes nothing the second time.

### e2e / ops
- A manual `docs/ui-test-plan.md` row: trigger the endpoint with the key → verify the audit summary row and that the
  inbox still shows recent notifications.

### Postman
- Add an `Internal / Retention` request (with the `X-Retention-Key` header) to the collection.

---

## 5. Rollout phases
1. **Config + endpoint + job** (no destructive default on first deploy — run in a **dry-run/report mode** first, logging
   counts without deleting, so Javed can see volumes).
2. Add the **indexes**.
3. Flip the job to **live delete** after reviewing the dry-run counts.
4. Wire the **Cloudflare Worker** daily trigger.
5. Add **R2 attachment expiry** for archived posts (separate, after the DB side is stable).

---

## Decisions captured (defaults — change any before implementation)
1. Notifications: delete everything older than **60 days**. ✅ (Javed)
2. Audit logs: **18 months**.
3. Attendance/marks: **keep forever** (revisit cold-archive later).
4. Financial records: **keep forever**, no pruning. ✅ (Javed)
5. Post attachments (R2): **expire 12 months** after the post is archived.
6. Onboarding events: **12 months** (resolved only). Poll responses: **6 months** after archive.
