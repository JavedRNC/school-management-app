# context.md — Prangan session-recovery / resume doc

> **Purpose:** one file an AI (or Javed) can read to understand what Prangan is, how we work, the current state, and exactly what to do next — **without asking questions**.
> **Maintenance rule:** update this file after anything important (a feature built, a release, a decision, a new pending item). Keep it optimized — condense old detail, keep the "Resume here" section accurate. `features.md` is the full feature backlog; this is the working-state summary.
> _Last updated: 26 Dec 2026._

---

## ⭐ RESUME HERE — current state & next steps

**Branches (26 Dec):** `dev` = `test` = **`250bd9d`** · `main` (PROD) = **`af0094b`** (prod is ~28 commits behind — nothing since the Dec-10 retention/backup/Maintenance line is in prod yet).

**QA (test) is 100% green on `250bd9d`:** api (195 pytest, route-gated), app, portal, **and qa-e2e (Playwright)** all pass. QA_ADMIN_PASSWORD secret is set correctly.

**In flight / decisions pending from Javed:**
1. **Prod cutover** — promote `test → main` (needs Javed's explicit "deploy to prod"). Then set prod env `RETENTION_TRIGGER_KEY` + confirm R2 creds, add a daily `POST /ops/retention/run` to the external scheduler, flip retention ON in the portal Maintenance page, prod smoke test.
2. **Remove public demo accounts (security/cost):** recommended = `SEED_DEMO=0` on prod **and** remove the demo cards from the app login (next release). If a `DEMO01` already exists in prod, delete it too. Awaiting go.
3. **Test schools in prod:** 3 hidden test schools (`TESTSCHOOL1/2/3`, Premium plan, no student cap) — **setup** delivered as Excel imports (`test_school_N_import.xlsx`, Merge; validated 0 errors). **History (attendance/marks/fees/notices) CANNOT be imported** (signed-backup-only guard) → needs a **seed script**; Javed to pick the route (recommended: one seed script for everything, env-flag gated).
4. **WhatsApp Business support** — plan in `docs/whatsapp-business-plan.md`; awaiting Javed's §9 decisions (scope, BSP vs direct, number, who-pays).
5. **Notifications expansion** — DONE on QA for notice/homework posted, fee rollout+generate, leave decisions (env-gated). Still open: results-published, consent/poll reminders.
6. **Notices & Homework expiry + auto-archive** — DONE on QA (schema v15). Prod needs the daily `/ops/retention/run` scheduler wired (already in the prod-cutover list) for auto-archive to fire.
7. **Receipt verify-QR** — NEXT pickup (deferred from the Dec-26 batch): new public `/public/receipt/verify` endpoint + signed token + QR on app/portal receipt. Build + review in isolation (new unauthenticated surface).

**Next milestone Javed named:** **Play Store direct-deploy pipeline** (service account + `r0adkll/upload-google-play` → auto-upload AAB to a track; keep prod submission manual).

**Play Store blocker (separate):** closed test needs **≥12 testers active 14 continuous days** before re-applying for production (count had dropped to 11).

**Time-sensitive feature:** **F50 academic session & year-end promotion** — needed before the next year-end rollover (~Mar–Apr).

**App rename (1 Jan 2027): the product is shown to people as "VidyaMesh"** (domain vidyamesh.com, contact contactus@vidyamesh.com). Only user-facing text, app/portal/website names and the logo changed (new logo: a white V of linked points on ink blue, no gold, `tools/brand/make_icons.py`); **"Prangan" stays everywhere in code/repo/routes/buckets/packages, Render services, env vars, R2 keys and the APK file names** (Prangan.apk etc., because servers and the website link to them). `backend/tests/test_brand.py` fails if the old name shows to people again. Website still on GitHub Pages; moving it to vidyamesh.com is for later.

**Consolidated worklist:** see **`docs/milestones.md`** (all milestones M1 launch · M2 infra · M3 features · M4 ops, with status). **Infra decisions (26 Dec):** target ~10 schools × 800 students is *not* big data (app already serves it on a 2-core box); biggest "feels-soft" levers are region + no cold-starts + CDN. **No India region on Render/Neon** (Singapore is closest; **AWS Mumbai is the only India-local option**). **Images → Cloudflare R2** (free egress, already used for backups). **Containerize (Dockerfile)** as the cheap, reversible portability hedge. Render+Neon cheaper now; AWS cheaper at large scale but more ops.

---

## 🔧 How we work (rules — follow these)

- **NEVER implement or push code until Javed explicitly says "implement" / "proceed" / "deploy".** Diagnose, discuss, plan first, then wait. (He has repeated this; it's his standing preference.)
- **Standard delivery pipeline (general rule, once Javed says go — follow this for every feature/change):**
  1. **Develop** the code.
  2. **Security + code review** → fix → re-review, repeating until no findings remain.
  3. **Add/modify/remove tests** — backend pytest **and** Playwright (UI + API). **Playwright must cover the feature's behaviour, incl. all validations/edge cases.**
  4. **Run all tests locally** (gated backend suite + mobile tsc + portal tsc) → fix anything red.
  5. **Deploy to QA** (`dev` → `test`).
  6. On QA: **run all tests** (checks: api/app/portal + qa-e2e against live QA) and do a **code/security review of the deployed state**; fix any issue back on `dev` and re-promote.
  7. **Notify Javed** with the outcome. (Prod/`main` only on his explicit go.)
- **Branch flow:** `dev` (Claude commits here) → `test` (QA; fast-forward `git push origin dev:test`) → `main` (PROD; only on Javed's explicit go). **Never push features straight to main.**
- **Docs don't trigger CI** (checks.yml paths are backend/portal/mobile only) — safe to commit docs to dev.
- **features.md** = backlog; add requests + suggestions, build only on "implement".
- **Reviews:** important changes get an independent code review (separate agent/model) before QA. High-stakes verification by a fresh agent.
- **Naming:** use "prangan" in every new name. Legacy exceptions kept: the old PROD Render service URL `school-api-7y80` and the repo name.
- **Owner:** Javed (GitHub `JavedRNC`), works from an Android phone (+ iPhone, Windows PC available). Repo `JavedRNC/school-management-app` (PUBLIC, Claude has push access).
- **Claude's sandbox cannot reach onrender.com / Cloudflare** (allowlist = package registries + GitHub). Verify live endpoints via the browser (Chrome) or ask Javed; pentests run locally with `RENDER=true`.

---

## 🌐 Environments & live infra

| Env | Branch | API (Render) | Portal (Render static) | DB (Neon) | App build |
|---|---|---|---|---|---|
| **DEV** | `dev` | prangan-api-dev · https://prangan-api-dev.onrender.com | prangan-portal-dev | prangan dev DB | Prangan Dev (`com.javedrnc.prangan.dev`, release `dev-apk`) |
| **TEST/QA** | `test` | prangan-api-test · https://prangan-api-test.onrender.com | prangan-portal-test | prangan-test | Prangan Test (`com.javedrnc.prangan.test`, release `test-apk`) |
| **PROD** | `main` | school-api-7y80.onrender.com (legacy name) | prangan-portal | Neon prod | Prangan (`com.javedrnc.prangan`, release `latest-apk`) |

- Render API start: root `backend`, `uvicorn app.main:app --host 0.0.0.0 --port $PORT`. Free instances **sleep when idle** (cold start ~1 min; qa-e2e wait step tolerates it).
- **Firebase** project `prangan-b9556` (all 3 Android apps) for FCM push; needs `FIREBASE_SERVICE_ACCOUNT` env.
- **Cloudflare R2** (off-site backups, F52): QA bucket **`prangan-backups-test`** (account `576afcd974302770594c1ca2bc82461c`). Layout: whole-DB dumps `_database/Prangan-DB-<ts>.zip` (keep 30), per-school `<code>/Prangan-Backup-<code>-<ts>.xlsx` (keep 10). Env: `R2_ENDPOINT`/`R2_ACCOUNT_ID`, `R2_ACCESS_KEY_ID`, `R2_SECRET_ACCESS_KEY`, `R2_BUCKET`, `BACKUP_TRIGGER_KEY`. **R2 token must be Object Read & Write** (a read-only token → `AccessDenied` on PutObject). Bucket must be private (contains PII + password hashes).
- **Website** (marketing): `website/` static bilingual site → GitHub Pages (`.github/workflows/website.yml`). Distinct from the portal. Has `privacy.html` + `delete-account.html` (Play Store requirements).

### Admin login / recovery (platform admin: login `admin`, school code `ADMIN`, `school_id` NULL)
- No default password: if `ADMIN_PASSWORD` env unset, seed generates a **random** one printed once in Render logs. Set **`ADMIN_PASSWORD`** (known value) for a stable login.
- **Lockout:** 5 wrong/network → 15-min network block; 25 wrong/account → 15-min account lock.
- **Recovery:** set env **`ADMIN_RESET_PASSWORD`** → restart → it resets admin pw, clears lockout + rate-limit, forces change → log in, change pw → **remove the env var** (it re-resets on every boot while present).
- **`QA_ADMIN_PASSWORD`** GitHub secret must equal the TEST server's admin password (feeds `E2E_ADMIN_PASSWORD` for qa-e2e). Easiest: set `ADMIN_PASSWORD` on prangan-api-test to a known value and use the same in the secret.

---

## 🧱 Stack & repo layout

- **backend/** — FastAPI, SQLAlchemy 2, Postgres (SQLite for tests/local), PyJWT, bcrypt. `pytest -q` (SQLite; also PG via TEST_DATABASE_URL). `db.py` pool_pre_ping+recycle for Neon suspend; `main.RequestGate` (MAX_ACTIVE=8, MAX_WAITING=400, 503 after 20s) sheds overload.
- **mobile/** — Expo SDK 58, RN 0.88, Expo Router (`src/app`), TS strict. Themes "Chalk" (default, chalkboard green #1E4D3F + marigold #E8A317; follows dark mode), "Register" (light), "Marigold Night" (dark) — Me → Appearance. Fonts bundled (Mukta/Bricolage/Lexend/Sora). Token in expo-secure-store. Runs on Javed's phone via Termux + Expo Go.
- **portal/** — React + TS (Vite, HashRouter), Admin + Principal parity with the app + public "Register your school". Token in sessionStorage. UI kit in `src/kit.tsx` + `src/ui`; nav in `layout.tsx`; lazy routes under role Guards.
- **website/** — static marketing site (see above).

### Key backend subsystems
- **Multi-tenant:** every record has `school_id`; `deps.py` enforces tenant isolation. Roles: admin, principal, vice_principal, coordinator, teacher, student, parent.
- **Auth:** school-code + login-id + password; JWT carries a pw stamp (all sessions end on password change/reset); `client:"web"` = portal (Admin/Principal only). `require_area` / `require_module` gating.
- **Plans/modules (F26/F51):** Basic (core, ₹15) / Pro (+extra_roles, communication, leaves, fees, payments, transport, staff_attendance, payroll, admissions, ₹25) / Premium (everything incl id_cards, gallery, ₹40). `require_module` genuinely gates features; VP/Coordinator need `extra_roles` (Pro+). `School.max_students` caps students (settable in portal SchoolDetail → "Most students allowed").
- **Fees (F10/F11/F14):** FeeConfig, FeeBatch, FeeItem, FeePayment, ReceiptCounter (per school + Apr–Mar year). Only confirmed payments count; cancel never edits. Payments A (counter) + B (UPI QR+confirm) done; C (gateway) later.
- **Payroll (F36):** principal-only module `payroll`; PayrollRun/Payslip; Prangan records payments only, moves no money.
- **Data import/export (F30/F31):** `databook.py` (template vs backup) + `dataimport.py`. **Template = setup sheets only (no history, no passwords).** **History (attendance, marks, fees records, notices, leaves, payroll) imports ONLY from an unchanged, server-signed backup** (HMAC from the server secret) — a hand-made/edited file imports people/structure and **silently skips history** (security guard). Import modes: Merge (adds/updates, no delete) / Replace (wipes first; needs school code + own password; auto pre-Replace snapshot).
- **Retention (Dec 2026):** `retention.py` prunes notifications (60d), audit_logs (548d), onboarding_events (365d), poll_responses (180d). **Financial/academic/attendance kept forever.** Controlled from the **portal Maintenance page** (Platform → Data cleanup) via `meta` flags `retention_enabled`/`retention_dry_run` — ships **OFF + report-only**. Endpoints: admin `GET/PUT /admin/retention`, `POST /admin/retention/preview|run`, `POST /admin/backup/run`; key-gated `POST /ops/retention/run` (`RETENTION_TRIGGER_KEY`, `X-Retention-Key`). Docs: `docs/RETENTION.md`, `docs/db-retention-plan.md`.

---

## 🧪 Testing & CI

- **`.github/workflows/checks.yml`** (push to dev/test/main): jobs **api** (pytest, `API_ROUTE_GATE=1` → every endpoint must have a ≥1 successful 2xx test call or the run fails), **app** (mobile tsc + Playwright e2e), **portal** (build + Playwright e2e). Pinned `ubuntu-24.04`. Paths: backend/portal/mobile only (not docs).
- **`qa-e2e.yml`** (push to test, or manual `workflow_dispatch`): portal Playwright vs **live QA**, needs secret `QA_ADMIN_PASSWORD`; `wait_for_deploy.py` waits for the commit to be live. Tests build/clean their own school `E2EQA1`.
- **`android-apk.yml`**: builds APK (+ PROD also builds `.aab` for Play). Signing secrets `ANDROID_KEYSTORE_B64` + `ANDROID_KEYSTORE_PASSWORD`.
- **Test registry:** `@pytest.mark.tc(id,title)` markers; `docs/test-cases.md` generated by `tools/test_cases.py` (CI runs `--check`; regenerate when adding/renaming a TC). Markers: smoke/sanity/regression. Counts (26 Dec): backend ~195, portal e2e ~99, app e2e ~36.
- **Local gotchas:** run app code with `PYTHONPATH=backend` (not `-I`, which drops cwd); set `JWT_SECRET` (≥32 chars) before importing app for anything that signs (import probe needs it); shared-DB across test files in a full run.

---

## ⚠️ Gotchas

- Sunday = holiday → dashboards use last school day; `SCHOOL_TZ`/`SCHOOL_TZ`=Asia/Kolkata. Some tests are date-fragile (fixed to skip/neutralize on closed days).
- Marks entry caches unsaved marks in AsyncStorage (per teacher+exam+class+subject, ~½s debounce, 7-day expiry) — a tab switch doesn't lose them (F49).
- Any component rendered inside a Sheet/screen must be defined at **module scope**, else it re-mounts and re-animates each keystroke (the exam-name "blink", F49).
- Staff check-in radius principal-settable 5–1000 m; GPS blocks mocked location / tampered readings (audited).
- Termux: DevTools "arm64" error on start is harmless; Expo rewrites tsconfig locally.
- `npx expo install` + `api.expo.dev` blocked by the sandbox proxy → install deps via npm using versions from `expo/bundledNativeModules.json`.
- Claude can't edit GitHub **releases** from this session (403) and can't read repo **secrets** via API (proxy 403) — but CAN dispatch workflows (`gh workflow run`) and read runs.

---

## 📦 Deliverables produced this session (files, not committed unless noted)

- **`Prangan-API.postman_collection.json`** — full sequential Postman collection (205 requests, 22 workflow folders, auto token-capture, example bodies). Delivered as a file.
- **`test_school_1/2/3_import.xlsx`** — setup-data imports for the 3 test schools (validated). History not includable (see above).
- **`docs/whatsapp-business-plan.md`** — WhatsApp Business plan (awaiting decisions).

---

## 🗂️ Feature status

See **`features.md`** for the full backlog (F1–F53 mostly ✅). **Not yet built:** F21 ID cards, F23 admissions, F27 gallery (all need image storage), F11-C online payments, **F50 academic session & promotion (time-sensitive)**. Follow-ups inside built features: fee late-fine + logo/QR on receipts; payroll pro-rata/PF-ESI-TDS/bank-file/VP-access. Idea pool (unrequested) listed at the end of features.md.

---

## 📜 Condensed changelog (newest first)

- **27 Dec — Biometric F56 Phase 2 (on QA):** shared office scanner station. Principal issues a station key (stored hashed, shown once); the station sends a matched template reference which maps to an enrolled staff member and marks check-in/out (no geofence). Station-key auth, scanner-mode + tenant gated, no raw biometrics stored. Portal station+enrolment management. Tests TC-B-195..198 + TC-P-025; gated 215; checks + qa-e2e green.

- **27 Dec — Biometric staff attendance F56 Phase 1 (on QA):** principal picks a school-wide source (off/phone/scanner); phone mode binds one principal-approved device per staff and requires a signed single-use challenge at geofenced check-in/out (server keeps only the public key). Portal approval UI; mobile enrol + signed check-in with an injectable signer (mock in dev/QA, hardware signer in the dev build). Scanner mode + the phone hardware signer are Phase 2. Tests TC-B-190..194 + TC-P-024; gated 211; checks + qa-e2e green.

- **26 Dec — Import marked-up file + full per-row validation (on QA):** download a copy of your workbook with a red first column listing each row's problems; re-upload with or without it (ignored on import). Every bad column in a row is now reported at once. 50k-issue cap keeps a 20k-row all-bad file within 512 MB; structural empty/no-sheets/unknown-column handling. Tests TC-B-186/187/188/189 + portal TC-P-023; gated 206; checks + qa-e2e green.

- **26 Dec — Excel import validation hardening (on QA):** up-front length (DB-aligned, error not truncate) + charset (allow Indian-language names, block control/invisible chars) + fuller required/enum checks; enriched Read me rules sheet; Merge/Replace + all-or-nothing intact. Tests TC-B-183/184/185 + portal TC-P-022. Gated suite 202; checks + qa-e2e green. **General rule added to How-we-work:** the standard develop→review→test→QA→QA-review→notify pipeline.

- **26 Dec — post expiry/auto-archive + notifications expansion (on QA, not prod):** notices/homework gain optional `expires_on`, auto-archived (reversible) the day after via the daily ops trigger + manual run (schema v15, additive; backup carries it; portal + app composers get an expiry field). Reused the F47 notifier to alert on: notice/homework posted (class/school audience), fee rollout + monthly generate (parents), leave approve/reject (applicant) — each env-gated (POST_/FEE_/LEAVE_NOTIFY). No new endpoints. Tests TC-B-178/180/181/182 + portal TC-P-020.5. Full gated suite 199 + qa-e2e green on QA (`0a998dd`). `checks.yml` gained workflow_dispatch.
- **Dec 2026 — retention + off-site backups + ops controls (on QA, not prod):** DB retention job (notifications 60d etc., financial forever) made portal-controlled (Maintenance page, meta flags, OFF+dry by default); manual "Run cleanup now" + "Back up the database now" buttons; key-gated `/ops/retention/run`. **F52** daily R2 backups (per-school xlsx keep-10 + whole-DB NDJSON zip keep-30). All green through qa-e2e on `250bd9d`.
- **F53 (12 Dec):** form validation toasts name the failing field; Notices FAB "Add new". Date-robust test fixes.
- **F51 (10 Dec):** default plans Basic/Pro/Premium aligned to the website; guarded migration renames Standard→Pro, sets prices only for untouched ₹0 plans.
- **F50 (10 Dec, requested, NOT built):** academic session & year-end promotion — needed before next year-end.
- **F47/F48 (9 Dec):** attendance→parent push + in-app notifications (bell + inbox); `notifications` table (v13), `notifier.push_and_store`, scope `ATTENDANCE_NOTIFY=changed|all|absent`. Posts button "Add new".
- **F49 (9 Dec):** exam-name blink fix, unsaved-marks cache, settable check-in distance 5–1000 m.
- **F45/F46 (7 Dec):** school login search by name/number/code (`public/schools/search`, `School.number` v12, first in-place column add); principal stat tiles open the right tab.
- **F40/F41 (24 Nov):** teachers can add/edit students & their parents (per-class grants, levels edit/add); audit log for (almost) everything. F40 v2 levels + add endpoints.
- **F42/F43/F44 (25 Nov):** stress test to 1500 (found+fixed a request-gate deadlock); fresh DEV/TEST data + full-size DEMO01 (526); auth pentest (fixed cf-connecting-ip rate-limit bypass).
- **F38/F39 (23 Nov):** "Chalk" redesign + three selectable themes.
- **F36 (17 Nov):** payroll & payslips (Pro+); in the signed backup only.
- **F34/F35 (12–14 Nov):** web portal (Admin+Principal parity) + public onboarding + FCM push + security hardening; released to prod. Three environments (DEV/TEST/PROD) formalized.
- **F28–F33 (11–12 Nov):** period timings, add-many, Excel import/backup, save-to-phone, server-hidden-from-non-admin.
- **Phases 1–3 (9 Nov):** multi-school + school-code login, roles, privacy, subscriptions, archive, calendar, attendance rules; Phase 2 banners/leaves/polls/GPS staff attendance/transport; Phase 3 fees.
- **8 Nov:** stack chosen — Expo RN + FastAPI, Neon Postgres, Render; Material→later "Chalk" redesign.
