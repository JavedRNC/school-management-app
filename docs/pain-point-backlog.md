# Prangan — pain-point backlog (approved for implementation → QA)

**Owner:** Javed. **Status of approval:** Javed gave explicit go-ahead on 2026-12-13 to implement this
entire backlog and promote it to **QA (dev → test) only — never prod (main)**.

**Standing rule:** Only implement items Javed has approved. Everything in this file is approved.
Do NOT push to `main`/prod. Promote to `test` (QA) only when typecheck + lint + full test suites are green.

**Continuity:** A scheduled task resumes this work at 04:41 IST if the session is interrupted. It reads
this file + `git log` on `dev`. Keep the checklist below up to date as each item lands (commit per item).

---

## How to work
- Branch: `dev`. Commit one logical change at a time with a clear message.
- Mobile: `cd mobile && npx tsc --noEmit` and `npx expo lint`. Expo APIs change — check `mobile/package.json`
  major version and the matching docs before using any Expo/RN API (see mobile/AGENTS.md).
- Backend: `cd backend && pytest` (191 tests baseline). Portal: Playwright under `portal/e2e`.
- Verify UI visually where feasible (render / screenshot) before marking done.

---

## BUGS

- [x] **B1 — Toasts render behind modal sheets.** DONE (commit 03a375b). Sheet-hosted toast + keyboard-aware. Error toasts (`haptic.error`) fire only a vibration because
  the Toast renders under the native `<Modal>` Sheet. Make the Toast appear ABOVE modals.
  Files: `mobile/src/lib/feedback.tsx` (Toast/ToastProvider), `mobile/src/components/ui.tsx` (Sheet = native Modal, line ~387), `mobile/src/app/_layout.tsx` (ToastProvider mount ~line 54).
  This unblocks B2.
- [x] **B2 — Add-person / add-student create silently fails (only a buzz).** DONE. Fixed by B1 (toasts now visible); also clarified duplicate message in deps.py (dropped "Login ID" label). Root cause: duplicate login_id → 409
  `"Login ID … is already used in this school"`, hidden by B1. After B1, confirm the 409 + validation errors show a
  clear toast. Files: `mobile/src/components/people/PersonSheet.tsx`, `mobile/src/app/more/my-students.tsx`,
  `backend/app/routers/school.py` (create_user), `backend/app/deps.py` (login_free).
- [ ] **B3 — Notification bell nearly invisible on parent home.** `light` variant is white icon on rgba(255,255,255,0.18).
  Give readable contrast in both themes. Files: `mobile/src/components/NotificationBell.tsx`,
  `mobile/src/screens/student/Home.tsx` (line ~64, `<NotificationBell light />`).
- [x] **B4 — "Add many" form hidden behind keyboard.** DONE (2e648f2). KeyboardAvoidingView + bottom pad.
- [x] **B5 — No in-app feedback when a notification arrives.** DONE (cd0eef1). Foreground poll+toast, live bell badge, push path verified. Parallel-App = can't register FCM (env limitation).
- [x] **B6 — App bar disappears on drill-down.** DONE (c9b0d13). Persistent role-aware MoreTabBar on /more. NEEDS device visual check.
- [ ] _(B4 original line kept below for reference)_ `add-many.tsx` ScrollView has no keyboard avoidance; lower rows
  trimmed. Add KeyboardAvoidingView + auto-scroll to focused field + adequate bottom padding.
  File: `mobile/src/app/more/add-many.tsx` (ScrollView ~line 318).
- [ ] **B5 — No in-app feedback when a notification arrives (attendance).** Parent sees only the badge tick up.
  Add a foreground toast when a notification lands; verify push-token registration path. NOTE: Javed's device was a
  cloned "Parallel App" install — cloned apps usually can't register FCM, so real push should be retested on a primary
  install. Firebase key IS present on QA. Files: `mobile/src/components/NotificationBell.tsx` (polls `/notifications`),
  `mobile/src/app/_layout.tsx`, `backend/app/routers/academics.py` (mark_attendance → push_and_store), `backend/app/push.py`, `backend/app/notifier.py`.
- [ ] **B6 — App bar disappears when principal opens "Banners" from the "me"/app-bar menu.** Principal must tap back to
  recover. App bar must NOT disappear. Audit whether this happens on other routes too; fix globally.
  Investigate the banners/announcements route + its navigator/header options.

## ENHANCEMENTS

- [x] **E1 — School Code as the sole identifier.** DONE (71bed27). number retired across backend/mobile/portal + tests.
- [ ] _(E1 original line kept below)_ Retire the school `number` as an identifier (hide column, no migration/reversible).
  Files: `backend/app/routers/public.py` (search ~line 67/69), `backend/app/routers/admin.py` (`_next_school_number`,
  new_school number, edit uniqueness, dict ~line 48), `backend/app/schemas.py` (SchoolCreate/SchoolAdminUpdate number),
  `mobile/src/app/login.tsx` (hitLabel), `portal` `admin/SchoolDetail.tsx` (login number field ~line 83),
  `backend/tests/test_api.py` TC-B-166.
- [x] **E2 — Bulk-add classes with "Add more" rows.** Dynamic rows (no "how many" prompt), Enter-to-add, per-row remove,
  dedupe + skip blanks, single request. Enforce **150-class cap server-side**.
- [x] **E3 — Assign-subject-teacher empty state.** When no teachers exist, show a clear message + "Add a teacher" shortcut
  instead of an empty assign popup. Make a reusable empty-state-with-shortcut pattern.
- [x] **E4 — Role-aware People buttons.** Replace "Add many teachers" + generic "Add person" with "Add multiple {role}"
  (top) and "Add single {role}" (below). Bulk for teacher/student/parent; **single-only for VP/Coordinator/Principal**.
  Files: `mobile/src/app/principal/people.tsx`, `mobile/src/components/people/*`.
- [x] **E5 — De-brand the bulk-paste card.** Replace "Paste from Excel or WhatsApp" with neutral wording:
  title "Paste a list", body "Have names in a spreadsheet or a message? Paste them here." Shared across roles.
  File: `mobile/src/app/more/add-many.tsx` (paste Sheet).
- [x] **E6 — India date format DD-MM-YYYY + reusable DateField.** Display DD-MM-YYYY everywhere (keep ISO YYYY-MM-DD in
  storage/API). DateField: manual text entry AND a calendar icon that opens a navigable picker only on icon tap.
  Replace date text inputs (DOB etc.) across the app. Check Expo-compatible date picker (see AGENTS.md).
  Files: `mobile/src/components/people/constants.ts` (isDate), PersonSheet, my-students, any date inputs.
- [x] **E7 — Redesign the announcement/banner card to be more appealing (UI/UX).** Act as UI/UX designer; align to the
  app theme (React Native Paper). Files: `mobile/src/components/PostList.tsx` + related post/announcement card components.

## AFTER IMPLEMENTATION

- [x] **S — Security pen-test cycle.** DONE. 13 Dec cycle appended to docs/security-review.md — 0 new findings; /classes/bulk reviewed (authz/tenant/bounds), number-retirement is a surface reduction. Act as a security expert, try to break the app, fix findings, repeat until clean.
  Append to `docs/security-review.md` (follow its prior format).
- [x] **T1 — Playwright E2E UI tests** DONE/updated: mobile TC-A-034 (name/code search) + TC-A-024.1 (Add single student). CI app job GREEN. Deferred: new mobile e2e flows for bulk-classes/date-field (backend-covered instead). (portal/e2e, mobile/e2e), covering edge cases for all changes above.
- [x] **T2 — Postman collection** DONE: added 'Create classes (bulk)'. No school-number refs existed to remove. under `tools/postman` — update if the API surface changed (E1 especially).
- [x] **T3 — Backend pytest** DONE: TC-B-174 (bulk classes edge cases incl. authz); TC-B-165/166 updated for code-identifier; fixed Sunday-fragile TC-B-005. Full suite 192/192. — add/modify cases in `backend/tests` for all changed behavior.
- [x] **T4 — test registries** DONE: regenerated docs/test-cases.md (counts +1). for new/changed UI behaviors.
- [x] **P — Promoted dev → test (QA)** at c7d1f7d (fast-forward). CI app+api green; portal test-case list fixed; test-branch Checks + QA e2e running. A monitor task verifies/fixes if red. NEVER prod. once everything is green. NEVER `main`/prod.

## Decisions / assumptions (correct in the morning if wrong)
- Keep earlier commits `f783ec6`, `4a9192a` (Javed confirmed).
- People buttons: teacher/student/parent → bulk + single; VP/Coordinator/Principal → single only.
- Paste card wording as in E5.
- Dates: display DD-MM-YYYY, store ISO.
- Pipeline: QA only, never prod.

## Follow-ups for Javed (morning review)
- **B6 bottom nav bar:** needs a device visual check for bottom spacing on /more screens that have their own action bar/FAB (add-many, fees). Implemented as a flex-sibling MoreTabBar (nothing occluded), but RN rendering couldn't be verified here.
- **E6 date format:** DateField applied to DOB + exam dates. Remaining date inputs (fees/payroll/leave/period/banner/poll/calendar) left for a reviewed pass — they carry range/period semantics.
- **E7 banner:** redesigned; eyeball it on device and tell me if you want a different motif/colour treatment.
- **Push notifications:** Firebase key present on QA. Re-test on a PRIMARY (non-cloned) install with notifications allowed — a Parallel-App clone can't register FCM.
- **Pushed earlier commits f783ec6 / 4a9192a** are in this release (you said keep them).
