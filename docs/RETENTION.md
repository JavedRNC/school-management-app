# Data cleanup (retention) — how it works

Keeps the database small and fast by deleting old, low-value rows every day. **Records are never touched.**

## What it deletes (and what it never does)
| Deleted when old | Kept forever |
|---|---|
| Notifications (> 60 days) | Fees, payments, receipts, subscriptions |
| Activity/audit logs (> 18 months) | Marks, exams |
| Onboarding events of resolved requests (> 12 months) | Attendance (student + staff) |
| Poll responses (> 180 days after the poll is archived) | All school, class, user & account data |

The cleanup code only ever references those four tables, so it **cannot** delete anything with lasting value.

## Turning it on — from the admin portal
Go to **Platform → Data cleanup** (admin portal only; it is not in the mobile app).

- **Automatic cleanup** — the master on/off. While off, nothing is ever removed.
- **Report only (dry-run)** — while on, cleanup only *counts* what it would delete and deletes nothing. Turn it
  **off** to let it actually delete.
- **Preview what would be deleted now** — shows the current counts without deleting, any time.
- **Last run** — when it last ran and how many rows it removed.

Recommended first time: turn **Automatic cleanup ON** but leave **Report only ON**, watch the "Last run" counts for
a few days, then turn **Report only OFF** to start real deletion.

Both switches are stored in the database (the `meta` table), so they persist and need no redeploy.

## One-time wiring (so the daily run actually fires)
The daily sweep is triggered by an external scheduler calling a protected endpoint (same pattern as the backup job):

1. Set an env var on the backend: **`RETENTION_TRIGGER_KEY`** = any secret string. (If unset, it falls back to
   `BACKUP_TRIGGER_KEY`.)
2. In the keep-warm/cron scheduler, add a daily call **right after the backup**:
   ```
   POST https://<api>/ops/retention/run
   Header: X-Retention-Key: <the key>
   ```
   Running it after the backup means anything it deletes is already in that day's off-site backup.

That endpoint respects the portal switches: if cleanup is OFF it does nothing; if Report-only is ON it only reports.

## Tuning the windows (optional)
The day windows default to the table above and can be overridden with env vars on the backend:
`NOTIF_MAX_DAYS`, `AUDIT_MAX_DAYS`, `ONBOARDING_EVENT_DAYS`, `POLL_RESPONSE_GRACE_DAYS`.

## Where it lives in the code
- `backend/app/retention.py` — the sweeps, settings (meta), batched deletes.
- `backend/app/routers/admin.py` — `GET/PUT /admin/retention`, `POST /admin/retention/preview` (admin-only, used by the portal).
- `backend/app/routers/backups.py` — `POST /ops/retention/run` (key-gated, for the scheduler).
- `portal/src/admin/Maintenance.tsx` — the **Platform → Data cleanup** page.
- Tests: `TC-B-175`. Postman: "Retention sweep (dry-run)".

## Safety summary
- Off by default, report-only by default, and inert until the scheduler is wired — three independent safeguards.
- Deletes in small batches (no long DB locks). Runs after the daily backup. Writes an audit entry each run.
