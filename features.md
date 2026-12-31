# 🏫 Prangan — Feature Backlog

> **How this file works**
> Javed adds feature requests here over time. Claude records them, adds suggestions, and **implements only after Javed says "implement"** (for a feature, a group, or a phase).
>
> **Status:** 📝 Requested · 💡 Suggested by Claude · 🚧 In progress · ✅ Done · ⏸️ On hold
> **Size:** S (hours) · M (a day) · L (several days)

_Last updated: 9 Nov 2026 — **Phase 2 built** (banners, leaves, consent forms & polls, GPS staff attendance, transport); **Phase 1 built** (multi-school, admin, roles, privacy, subscriptions, parents, archive, calendar, working days, attendance rules)_

---

## 📋 At a glance

| # | Feature | Status | Size | Phase |
|---|---|---|---|---|
| F1 | Multi-school platform + **school code** login | ✅ Done | L | 1 |
| F2 | Super Admin (add schools, manage all users & data) | ✅ Done | L | 1 |
| F3 | Secure one-way passwords + temporary password flow | ✅ Done | S | 1 |
| F13 | **Parent login** | ✅ Done | M | 1 |
| F12 | **Soft delete / Archive** (active flag on all records) | ✅ Done | M | 1 |
| F4 | Configurable working days / weekly off | ✅ Done | M | 1 |
| F18 | **School calendar & holidays** (yearly, set by Principal) | ✅ Done | M | 1 |
| F5 | Attendance: class teacher **compulsory**, others optional | ✅ Done | S | 1 |
| F6 | Toasts on all important actions | ✅ mostly · 📝 audit | S | 1 |
| F7 | Richer, easier UI (cards, shadows, glows) | ✅ partly · 📝 polish | M | ongoing |
| F15 | **Announcement banner** with images | ✅ Done (image via https link; upload needs storage) | M | 2 |
| F8 | Teacher leave requests & Principal approval | ✅ Done | M | 2 |
| F9 | Transport management | ✅ Done (transport fee per route in Phase 3) | L | 2 |
| F10 | **Monthly fees**, fee receipts & ledger | ✅ Done (Phase 3) | L | 3 |
| F14 | **Roll out extra fees** (activity/exam/maintenance) to school, classes or students | ✅ Done (Phase 3) | M | 3 |
| F11 | Fee submission (payments) | ✅ A + B done · C (gateway) later | L | 3–4 |
| F17 | **APK builds via GitHub Actions** | ✅ Done (debug-key signed APK; Play Store signing later) | S | any time |
| F24 | **Roles: Vice Principal / Coordinator** (limited powers) | ✅ Done | M | 1 |
| F25 | **Privacy & data access** (Admin sees only allowed data) | ✅ Done | M | 1 |
| F26 | **School subscriptions** (modular plans, free/sponsored schools, manual config) | ✅ Done (billing via Admin; online payment later) | L | 1–2 |
| F19 | **Student leave by parent** | ✅ Done | S | 2 |
| F20 | **Consent forms & polls** | ✅ Done | S | 2 |
| F22 | **Staff attendance (GPS geofence)** | ✅ Done (selfie needs storage) | M | 2 |
| F21 | **Digital ID card** (photo + QR) | 📝 | M | 3 |
| F23 | **Admissions & enquiries** | 📝 | M | 3 |
| F27 | **Photo gallery** | 📝 | M | 3 |
| F28 | **Period timings (bell schedule)** — number of periods, start/end times, breaks | ✅ Done (Phase 4) | S–M | 4 |
| F29 | **Add many people at once** (students / teachers / parents / staff) | ✅ Done (Phase 4) | M | 4 |
| F30 | **Excel import of all school data** (multi-tab template, preview, all-or-nothing save) | ✅ Done (Phase 4) | L | 4 |
| F31 | **Export / backup & restore** (same Excel format, re-importable) | ✅ Done (Phase 4) | L | 4 |
| F16 | **App update pop-up** (optional / mandatory) configured by Admin | ✅ Done 11 Nov (APK prompt; EAS over-the-air updates still later) | M | 4 |

---

## ✅ Decisions (answered by Javed — 9 Nov 2026)

| Topic | Decision |
|---|---|
| Login | **School code + login ID + password.** No email, no OTP. |
| Accounts | Principal creates Teacher, Student and Parent accounts with a **temporary password**. |
| Super Admin | Adds schools; manages Principals, Teachers, Students, Parents. **Sees only allowed data** (updated 9 Nov — see F25). |
| Attendance | **Class teacher must mark** daily attendance; other teachers **may** mark (optional). |
| Accountant role | **Not needed.** Principal handles fees. |
| Extra fees | Principal can roll out fees (exam, activity, maintenance…) to **whole school, chosen classes, or chosen students**. |
| Parents | **Parent login: yes.** |
| Deleting | **Soft delete / archive** using an *active* flag — nothing is erased. |
| Student fee | Charged **monthly** per student. |
| App structure | **One app, different interface per role** (see "Architecture" below). |
| Login IDs | Teacher = employee code · Student = admission number · Parent = mobile number · Principal = set by Admin. |
| Monthly fee amount | **One amount for every student** (no per-student amounts). Built as a per-class amount with a "same for all classes" option; per-student discounts only if needed later. |
| Banner images | Free image storage service (Cloudinary or similar). |
| App builds | **GitHub Actions** builds the installable APK in the cloud (free, no Expo account). |
| OTA updates | **Yes** — EAS Update on the **free plan** (1,000 users/month); Expo account needed only when F16 is built. Switch to self-hosted hot-updater if usage grows and cost matters. |
| School calendar | Each school's yearly holiday calendar, fully configurable by the Principal (F18). |
| Business model | **Modular subscription**: schools pay for the modules they use; Admin can configure plans manually and give any school modules **free** (F26). |
| New features chosen | Student leave by parent, consent forms & polls, digital ID card, GPS staff attendance, admissions & enquiries, Vice Principal/Coordinator roles, privacy compliance, school subscriptions, photo gallery. |

---

## 🧱 Phase 1 — Foundation

### F1 · Multi-school platform + school code login 📝 `L`
One app for many schools; every school is completely separate.

- **School**: code (e.g. `DPS042`), name, logo, address, phone, board, academic year, status (active/suspended).
- **Data isolation**: every record belongs to one school; users can never see another school's data.
- **Login screen**: `School code` → `Login ID` → `Password`. The app remembers the school code on that phone.
- **Login IDs** (no email) — ✅ confirmed:
  - Principal: chosen by Admin (e.g. `principal`)
  - Teacher: employee code (e.g. `T001`)
  - Student: admission number (e.g. `2024-0153`)
  - Parent: parent's **mobile number** (one parent account sees all their children)
- **School branding**: logo and name in the app header, receipts and report cards.

### F2 · Super Admin 📝 `L`
A superuser above all schools.

- **Schools**: add, edit, suspend/activate; set school code; create/reset the Principal.
- **Manage people in any school**: Principals, Teachers, Students, Parents — add, edit, reset password, archive/restore.
- **View data**: only what F25 allows (summaries by default; personal details only where permitted, and logged).
- **Platform overview**: totals of schools/students/teachers/parents, active users, recently added schools.
- **Audit log**: records every Admin view/change of a school's data — who, what, when (part of F25).
- **Subscriptions & modules** → see **F26**.
- App update settings → see **F16**.

### F3 · Passwords & temporary password flow ✅ / 📝 `S`
- ✅ Passwords are stored with **bcrypt (one-way)** — no one can ever read them, only reset them.
- 📝 Principal/Admin sets a **temporary password** when creating or resetting an account.
- 📝 On first sign-in with a temporary password, the user **must set a new password** before using the app.
- 📝 Password rules (min 6–8 chars, not same as login ID); temporary lock after repeated wrong attempts.
- Forgot password → ask the Principal to reset it (no email/OTP).

### F13 · Parent login 📝 `M`
- Login with **school code + mobile number + password** (temporary password from Principal).
- **One parent, many children**: switch between children at the top of the screen.
- Sees each child's attendance, results, timetable, homework, notices, **fees due/paid + receipts**, bus details.
- Gets the banner (F15) and update pop-up (F16) like everyone else.
- Principal links parents ↔ students (father/mother/guardian) from the student profile.

### F12 · Soft delete / Archive 📝 `M`
- Every main record gets an **active flag** (`is_active`) plus who/when archived.
- "Delete" becomes **Archive**: hidden from screens, reports and analytics, but kept in the database.
- **Archive screen** for Principal (and Admin): filter by type (classes, subjects, exams, posts, students…), **Restore** with one tap.
- History stays intact: a restored exam brings back its marks; a restored class brings back its timetable.
- Permanent delete only by Admin, if ever needed 💡.

### F4 · Working days / weekly off 📝 `M`
- **Settings → Working days**: multi-select (e.g. Mon–Sat, Sun–Thu, Mon–Fri).
- Used everywhere: attendance not required on off-days, timetable shows only working days, dashboard % skips off-days.
- Works together with the **School calendar (F18)** for one-off holidays.
- **2nd/4th Saturday off** 💡 option.

### F18 · School calendar & holidays 📝 `M`
Each school keeps its own yearly calendar, **fully configurable by the Principal**.

**Principal**
- Add a holiday: **name** (e.g. Diwali), **date or date range** (e.g. summer vacation 15 May – 30 Jun), type, optional note.
- **Types** (colour-coded): National holiday · Festival · Vacation · Exam · Event · Other.
- Edit or archive any entry; see the whole academic year at a glance.
- 💡 **Quick start**: copy last year's calendar, or start from a template of common Indian national/festival holidays and adjust.
- 💡 **Events too**: PTM, Sports Day, Annual Function — shown on the calendar but school stays open.
- 💡 Option to apply an entry to **selected classes only** (e.g. exam days for Class 10).

**Everyone (teachers, students, parents)**
- **Month view** with coloured dots + **list of upcoming holidays**; tap a day to see details.
- "Next holiday" card on the home screen 💡.
- 💡 Reminder notification a day before a holiday (with notifications).

**Effects across the app**
- Holidays count as **non-working days** (with weekly offs from F4): attendance isn't required or counted, dashboard and attendance % skip them, timetable shows "Holiday".
- Teachers can't mark attendance on a holiday (Principal can override if school opens unexpectedly).

 ✅ / 📝 `S`
- ✅ Teachers already mark attendance in the app; Principal can view/correct it.
- 📝 **Class teacher: compulsory** — dashboard flags any class not marked by its class teacher; reminder 💡 near the end of school day.
- 📝 **Other teachers: optional** — can mark (e.g. when the class teacher is absent); the record shows who marked it.
- 📝 Lock after the day ends; Principal can still edit (logged).
- 💡 "Late" and "Half-day" statuses; absence alert to parents (with notifications).

### F6 · Toasts ✅ / 📝 audit `S`
Every create / update / archive / approve / payment shows a clear success or error toast (with a light vibration), and Undo where possible.

### F7 · UI polish 📝 `M` (ongoing)
Cards with soft shadows, subtle glow on key cards, gradients, big touch targets, celebratory animations for big moments (attendance saved, leave approved, fee paid ✓).

---

## 📣 Phase 2 — Communication & Operations

### F15 · Announcement banner (with images) 📝 `M`
Shown at the top of the home screen **as soon as the user opens the app**.

- **Principal creates banners**: image (upload from phone), title, short text, optional button/link (e.g. "View notice").
- **Audience**: whole school, or chosen roles (teachers / students / parents) and classes.
- **Schedule**: start and end date; auto-hides when expired.
- **Several banners** → swipeable carousel with dots; tap to open full view.
- Option: **show once as a pop-up** on next app open for urgent news 💡.
- Admin can also show a **platform-wide banner** to all schools 💡.
- Tech note: images need cloud storage (e.g. Cloudinary / Supabase Storage free tier) — Render's free server can't keep uploaded files.

### F8 · Teacher leave requests & approvals 📝 `M`
- **Teacher**: apply (Casual / Sick / Earned / Other), dates, half-day, reason, optional photo of note; see Pending / Approved / Rejected with comment; cancel pending.
- **Principal**: pending inbox with badge, approve/reject with comment, calendar of who's on leave.
- 💡 Leave balance per type; substitute teacher suggestions for affected periods.

### F9 · Transport management 📝 `L`
- **Vehicles**: number, type, capacity, registration, insurance/fitness expiry (reminders 💡).
- **Drivers/attendants**: name, phone, licence + expiry.
- **Routes & stops**: ordered stops with pickup/drop times.
- **Assign students** to route + stop; seats used vs capacity.
- **Transport fee** per route/stop → added to the monthly fee (F10).
- Students/parents see bus, stop, timings, driver contact.
- 💡 Later: live bus location, "bus arriving" alerts, boarding attendance.

---

## 💰 Phase 3–4 — Fees

### F10 · Monthly fees, ledger & receipts ✅ `L`
> Built: per-class amounts, transport per route, due day, auto-bill current month, ledger, concessions/waive, one-off charges, receipts (GVPS/2026-27/0001 style, PDF share), cancel with reason, reports, defaulters with call/WhatsApp. Not yet: late fine rule, school logo, verify-QR on receipt.
**Setup**
- **Monthly fee: one amount for every student** — set once (optionally per class, with a "same for all classes" shortcut), plus optional transport fee per route, due day (e.g. 10th), late fine rule 💡.
- Per-student concession/discount — ⏸️ not needed now (can add later).
- At the start of each month the app **auto-creates that month's fee** for every active student.

**Ledger** (per student): month-wise due / paid / balance; overdue highlighted.

**Collect (Principal)**: record a payment (amount, months/fees covered, mode: Cash / UPI / Cheque / Bank / Online, reference no., date) → **receipt generated automatically** and ledger updated.

**Receipt**
- School logo, name, address, contact; **receipt no.** (sequential per school & year); date.
- Student name, class, roll no., admission no., parent name.
- Months/fees covered, itemised amounts, discount, fine, **total paid**, **amount in words**, mode + reference, **balance due**.
- Signature/stamp area; QR to verify 💡.
- **PDF download** and **share on WhatsApp**; visible to parent & student in the app.
- Receipts can be **cancelled with a reason**, never edited.

**Reports**: collected today/this month, by class, by mode; **defaulters list** (students with dues); fee widgets on the Principal dashboard.

### F14 · Roll out extra fees ✅ `M`
For one-off or occasional charges: Examination fee, Activity fee, Maintenance fee, Annual day, Trip, etc.

- Principal creates a fee: **name, amount, due date**, optional note.
- **Who pays**: ① whole school ② selected classes ③ selected students (search + multi-select, or "all of class except…").
- **Preview before sending**: "₹500 × 214 students = ₹1,07,000".
- The fee is added to each chosen student's ledger and shown to parents/students; a toast + notification 💡 announces it.
- Can be **archived** (if rolled out by mistake) — removes it from unpaid ledgers, keeps an audit trail.

### F11 · Fee submission (payments) ✅ A + B · C later `L`
Once paid → receipt created and ledger updated automatically.

| Option | How it works | Pros | Cons |
|---|---|---|---|
| **A. Record at counter** (start here) | Parent pays at school; Principal records it → receipt + ledger update instantly | No setup, no charges | Manual entry |
| **B. UPI QR + confirm** | App shows school's UPI QR; parent pays, enters UTR; Principal confirms with one tap | Cheap, familiar | Manual confirmation |
| **C. Online gateway** (Razorpay / Cashfree / PayU) | Parent pays in app; gateway confirms to server → receipt + ledger **automatic** | Fully automatic | Each school needs gateway KYC; ~2% per payment; webhooks/refunds/reconciliation |

**Path:** A → B → C. For C: hosted checkout/payment link (works without a custom app build), server-side signed webhook confirms payment, no duplicate receipts, each school's money goes to its own account.

---

## 📲 Phase 4 — App delivery

### F16 · App update pop-up (optional / mandatory) 📝 `M` — Admin page later
Admin controls which app versions are allowed.

- **Admin config** (per platform, Android/iOS): latest version, **minimum supported version**, update message, store/download link.
- On app open (and when returning to the app) it checks the server:
  - Version **≥ latest** → nothing shown.
  - Version **between minimum and latest** → **Optional update** pop-up: *Update now* / *Later* (asks again after a set time).
  - Version **below minimum** → **Mandatory update** full-screen block: only *Update now*; the app can't be used until updated.
- ✅ Decided: **Over-the-air (OTA) updates** with EAS Update: screen/logic changes reach phones **without a store download**; the pop-up is then only needed for bigger native changes. Saves time for every small fix.
- Needs a real app build (APK / Play Store) — in Expo Go this check is skipped.

---

### F17 · APK builds via GitHub Actions ✅ `S`
> Built: `.github/workflows/android-apk.yml` → expo prebuild + gradle assembleRelease (arm only) on every push to main touching mobile/ → APK on the `latest-apk` GitHub release. Signed with the template debug key (same key every build, so updates install over the old app). For Play Store: add a release keystore as GitHub secrets + build an .aab.
- A GitHub workflow builds a real, installable **Android APK** in the cloud — no computer and no Expo account needed.
- Runs automatically on every push to `main` (or on demand with a button in GitHub → Actions).
- Download the APK from the run's artifacts or a **GitHub Release** link, and install it on any Android phone.
- Version number taken from `app.json`; release builds signed with a keystore stored safely in GitHub Secrets (needed for Play Store later).
- Replaces the Termux + Expo Go setup for everyday users; Termux stays for live development.

---

### F24 · Roles: Vice Principal / Coordinator 📝 `M`
Extra staff roles with **limited powers**, created by the Principal.

- **Ready-made roles**: Vice Principal (almost everything except school settings, fees and subscriptions), Coordinator (selected classes: attendance, marks, timetable, notices).
- **Permission switches** per role, grouped by area: People · Classes & timetable · Attendance · Exams & marks · Notices & banner · Leaves · Fees · Transport · Admissions · Gallery · Settings. Each area: *No access / View / Edit*.
- **Scope**: whole school, or chosen classes only (for coordinators).
- The app shows only allowed tabs/buttons; the **server enforces** every permission (hiding buttons alone isn't security).
- Principal keeps full control and can't be limited.

### F25 · Privacy & data access 📝 `M`
Admin should see **only allowed data**; designed with India's **DPDP Act 2023** in mind.

- **Default for Admin**: school-level summaries only — counts, attendance %, fee totals, plan usage. No names, phone numbers or addresses.
- **Allowed fields per school**: each school's settings decide which personal fields Admin may see (e.g. names ✅, phone ❌, address ❌).
- **Support access** 💡: for a support request, the Principal grants Admin temporary full access (e.g. 24 hours); it expires automatically.
- **Audit log**: every Admin view/change of school data is recorded and visible to that school's Principal.
- **Masking** where useful: phone shown as `98XXXXX210` unless permitted.
- **Parent consent** on first login: short privacy notice + accept (stored with date).
- **Data rights**: export a school's data; archive/erase a person's data on request (Admin + Principal).
- Passwords one-way hashed (F3); data encrypted in transit (HTTPS) and at rest (Neon encrypts storage).

### F26 · School subscriptions (modular) 📝 `L`
Schools pay for **the modules they use**. Admin controls everything manually, including giving schools modules **for free**.

**Modules** (each can be ON/OFF per school)

| Module | Includes | Infra cost for us |
|---|---|---|
| **Core** (always on) | Logins (all roles), classes, timetable, attendance, marks, report cards, notices, calendar, banner (text), parent login | Low |
| **Communication** | Banner with images, consent forms & polls, push notifications | Low–Medium |
| **Leaves** | Teacher leaves (F8) + student leave by parent (F19) | Low |
| **Fees** | Monthly fees, extra fee rollout, receipts, reports (F10, F14, F11-A/B) | Low |
| **Online payments** | Gateway payments (F11-C) | Low (gateway fees paid per transaction) |
| **Transport** | Vehicles, routes, stops, student assignment (F9) | Low |
| **Staff attendance (GPS)** | Geofenced check-in/out, selfie optional (F22) | Medium (selfie storage) |
| **ID cards** | Student/staff ID cards with photo + QR (F21) | Medium (photo storage) |
| **Admissions** | Enquiries, follow-ups, online admission form (F23) | Low |
| **Gallery** | Event albums (F27) | **High** (storage + bandwidth) → storage quota per plan |
| **Extra roles** | Vice Principal / Coordinator (F24) | None |

**Pricing approach** (amounts set by Javed in the Admin panel — not hard-coded)
- **Per student per month** (matches how schools collect fees) with a **minimum monthly amount** per school.
- Core price + price of each add-on module, or **ready bundles**: *Basic* (Core) · *Standard* (Core + Communication + Leaves + Fees) · *Premium* (everything).
- **Storage quota** per plan (e.g. gallery/photos GB); extra storage as an add-on.
- Monthly or yearly billing (yearly discount optional).
- Pay-per-use items billed separately later: WhatsApp/SMS messages, AI features.

**Admin controls (manual)**
- Per school: choose bundle **or** switch modules individually; set **custom price** or **discount %**.
- **Free / Sponsored** flag: all or chosen modules free, with an optional end date (e.g. pilot schools, partners, NGOs).
- **Trial**: e.g. 30 days of Premium, then auto-switch to the chosen plan.
- Limits: max students, storage GB.
- Status: Active · Trial · Grace period · Suspended. On expiry → reminder → grace period → **read-only** (data never deleted, just locked from editing).
- Record payments received from schools (manual, like fee receipts) and generate an **invoice** PDF.
- Dashboard: revenue this month, schools by plan, expiring soon, free schools.

**How it works in the app**
- Each school has a **module list** stored on the server; the server rejects requests for modules the school doesn't have; the app hides those tabs and shows a friendly *"Available in Standard plan"* card to the Principal only.
- Usage meters: active students, storage used — shown to Principal and Admin.

---

## 🧩 Phase 2–3 — New modules (chosen 9 Nov)

### F19 · Student leave by parent 📝 `S`
- Parent applies: child, dates, reason (Sick / Family / Other), optional photo (e.g. doctor's note).
- **Class teacher approves/rejects** (Principal/VP can too); parent gets the result.
- Approved days show as **"On leave"** in attendance (not absent) and don't hurt the attendance warning the same way 💡.
- Class teacher sees "Who's on leave today" when marking attendance.

### F20 · Consent forms & polls 📝 `S`
- **Consent form**: e.g. "Trip to science museum on 20 Dec — ₹200". Parents tap **Yes / No** (+ optional comment); deadline; reminders.
- **Poll**: single/multiple choice for parents, teachers, or students (e.g. "Preferred PTM time").
- Audience: whole school / classes / roles. Live results with counts and a list of who hasn't responded.
- Export the list (e.g. students allowed on the trip). Optionally link a fee (F14) to a consent form 💡.

### F22 · Staff attendance (GPS geofence) 📝 `M`
- Principal sets the **school location** on a map + radius (e.g. 150 m).
- Teacher taps **Check in / Check out**; the app reads the phone's location and allows it **only inside the radius**.
- Optional **selfie** at check-in (setting); **fake-GPS apps detected** and blocked on Android.
- Late marks after a set time; works with working days, holidays (F4, F18) and approved leaves (F8).
- Principal: today's staff present/late/absent/on leave, monthly report.
- Location is read **only at check-in/out** — no background tracking (better privacy and battery).

### F21 · Digital ID card 📝 `M`
- Student and staff ID cards with **school logo, photo, name, class/role, admission no., blood group, parent phone, address**, validity year.
- **QR code** to verify the card (scan → shows the person is active in that school).
- View in the app; Principal can **print** cards as PDF (single or whole class, several per A4 page).
- Photo uploaded by Principal (or by parent, approved by school 💡).
- Template choice and colours per school 💡.

### F23 · Admissions & enquiries 📝 `M`
- **Enquiry**: parent name, phone, child, class sought, source (walk-in / call / website / referral), notes.
- **Pipeline**: New → Contacted → Visit scheduled → Applied → Admitted / Not interested; follow-up dates with reminders.
- **Online admission form**: a public link the school can share on WhatsApp/website; submissions arrive as enquiries.
- **Admit** in one tap → creates the student (and parent) account, with admission number and temporary password.
- Reports: enquiries this month, conversion rate, by source.

### F27 · Photo gallery 📝 `M`
- **Albums** per event (e.g. Sports Day 2026), for whole school or chosen classes.
- Principal/teachers upload many photos at once; photos are **compressed on the phone** before upload (saves data and storage).
- Parents/students view, swipe and download; who can upload is a permission (F24).
- **Storage quota** by plan (F26); old albums can be archived.

---

### F28 · Period timings (bell schedule) ✅ `S–M` — requested by Javed 11 Nov
Today the timetable has a fixed 5 numbered periods and no times. Proposal:
- **Principal → Classes → Setup → Period timings**: set how many periods, each period's start–end time, and breaks (Short break, Lunch) between periods.
- One school-wide schedule, with an optional **different schedule per weekday** (e.g. Saturday half day). Optional later: separate schedule per wing (Primary / Senior).
- Timetable, teacher home ("Now: Period 3 · 9-A Maths, ends 10:40") and student timetable show times; current period highlighted.
- Admin can view/edit it from the school page (support).
- Changing number of periods never deletes assigned periods silently: periods beyond the new count are listed and must be cleared first.

### F29 · Add many people at once ✅ `M` — requested 11 Nov
> Decisions (11 Nov): staff = existing roles only (Teacher, VP, Coordinator).
- People screen: next to "Add", an **"Add many"** button for the selected type.
- Grid of rows (add row / paste rows copied from Excel or WhatsApp); fields per type (students: name, admission no, class, roll, DOB, parent name + mobile → parent account auto-created/linked).
- Every row checked before saving; nothing saved if any row has an error; then one list of logins + temporary passwords to share/download.

### F30 · Excel import ✅ `L` — requested 11 Nov
- Download a template (.xlsx) from the app; tabs: Instructions, School, Classes, Subjects, Teachers, Staff, Students (+ parent columns), Parents, Period timings (F28), Timetable, Holidays, Fees setup, Transport.
- Upload → server checks every row → preview ("adds 12 classes, 800 students; 3 errors: row 23 class 9-C not found") → confirm → saved in one transaction.
- Re-upload updates existing records (matched by login ID / class name), adds new; never deletes. New users get temporary passwords (credentials file).

### F31 · Export / backup & restore ✅ `L` — requested 11 Nov
> Decisions (11 Nov): app asks Merge or Replace on every import (Replace needs the school code typed); backups keep passwords (bcrypt hashes in a hidden HMAC-signed sheet, honoured only for the same school + server); Admin can import/export only while the school grants support access.
- Principal exports the whole school to one .xlsx in the same format (plus history: attendance, marks, leaves, fees, receipts, notices, polls…), re-importable for restore.
- Restore into an empty/damaged school; audit-logged; personal data warning (DPDP).
- Platform-level safety net already: Neon point-in-time restore.

### F32 · Save files straight to the phone ✅ `S` — requested 12 Nov
> Javed: "Get the template" opens the share window instead of downloading the file.
- Android: "Get the template", "Download backup", login lists (CSV) and receipts save directly into a folder (first time: pick a folder, e.g. Downloads, using Android's folder picker; remembered after that). Toast: "Saved to Downloads · Open".
- Keep a small "Share" button next to it for sending on WhatsApp / email.
- iPhone: share sheet stays (iOS has no Downloads folder), but "Save to Files" shown first.

### F33 · Server details only for Admin ✅ `S` — requested 12 Nov
> Javed: server details must not be visible or changeable by anyone except Admin.
- Login screen: remove the "Server settings" link; the app always uses the built-in Prangan server.
- Me screen: hide the "Server" row for principal, staff, parents and students; show it only to Admin.
- Admin changes the server from Admin → Me after logging in (for testing / moving servers). Since nobody is logged in on the login screen, the only way there is a hidden gesture (e.g. tap the logo 7 times), and the change still needs an Admin login before it is kept.
- If someone already changed the server on their phone, the update resets it to the built-in server.

### F34 · Web portal, school onboarding requests, push notifications ✅ `L` — requested 12 Nov (on DEV/TEST)
- Portal for Admin and Principal, public "Register your school" page, admin review → school creation, app screens, Firebase push to Admin. See docs/portal.md.

### F35 · Portal: everything Admin and Principal can do in the app ✅ `L` — requested 13 Nov
> Javed: the portal must have the full functionality of the app for admin and principal, be highly interactive, be reviewed, and have full Playwright tests run in DEV and QA before production.
- Principal: people, classes, timetable, attendance, exams, notices, calendar, leaves, staff attendance, fees, transport, polls, banners, settings, archive, activity.
- Admin: add school, subscription and features, users, payments, plans, announcements, app updates.
- Ctrl+K page jump, drawers, phone layout with a More sheet. Browser tests in portal/e2e, run on TEST by the "QA browser tests" workflow. See docs/portal.md.

## 🖥️ Infrastructure & effort plan

**Today (free tier, fine for testing):** Render free API (sleeps when idle) · Neon free Postgres · no file storage.

**What real schools need**

| Need | Why | Option (approx. cost — confirm before buying) |
|---|---|---|
| API that doesn't sleep | First request after idle takes ~1 minute on free tier | Render paid instance (~$7/month to start) |
| Bigger database | More schools, photos metadata, audit logs | Neon paid plan when free limits are reached |
| **File storage** (photos, banners, ID cards, receipts PDFs) | Render can't keep files | **Cloudflare R2** (generous free tier, no download fees) or Cloudinary — one service for all images |
| Scheduled jobs | Monthly fee creation, subscription expiry, reminders | GitHub Actions scheduled workflow calling the API (free) or Render cron job |
| Push notifications | Alerts and reminders | Expo push service (free) / Firebase Cloud Messaging (free) |
| Backups | Safety | Neon point-in-time restore + weekly export |
| Optional paid per use | WhatsApp/SMS, AI, payment gateway | Billed to schools via F26 |

**Effort vs infra per feature**

| Feature | Dev effort | Infra impact | External service |
|---|---|---|---|
| F1 Multi-school, F3, F12 Archive | L | Low | — |
| F2 Admin, F25 Privacy, F24 Roles | L | Low | — |
| F26 Subscriptions | L | Low | — |
| F4 + F18 Calendar | M | Low | — |
| F13 Parent login | M | Low | — |
| F19 Student leave, F20 Consent & polls | S each | Low | Push (free) |
| F8 Teacher leaves | M | Low | — |
| F22 GPS staff attendance | M | Medium (selfies) | File storage |
| F15 Banner, F27 Gallery, F21 ID cards | M each | **Medium–High** (images) | File storage |
| F23 Admissions | M | Low | — |
| F9 Transport | L | Low | — |
| F10/F14 Fees & receipts | L | Low | PDF generation |
| F11-C Online payments | L | Low | Payment gateway |
| F16 Updates, F17 Builds | M / S | None | EAS (free), GitHub Actions (free) |

**Rule of thumb:** database-only features are cheap to run; anything with **photos** needs storage and should sit in paid modules with quotas.

## 🏗️ Architecture decision — one app or separate apps?

**Recommendation: ONE app, different interface per role** (what we already have). ✅

| Criteria | One app, role-based | Separate apps per role |
|---|---|---|
| Lightweight | ✅ Each role only loads its own screens; size difference is tiny (most of an app's size is the shared engine) | Slightly smaller each, but users with 2 roles (teacher + parent) need 2 apps |
| Maintenance | ✅ One codebase, shared components, one bug fix fixes all roles | 4 apps × builds, store listings, updates |
| Testing | ✅ One build to test; log in as each role | 4 builds to test and keep in sync |
| Updates (F16) | ✅ One version to manage | 4 versions, 4 update rules |
| AI maintenance | ✅ One repo, one `context.md`, one design system — easier for Claude to keep consistent | More context to juggle; easy for apps to drift apart |
| Security | ✅ Role checks happen on the **server**, so a student can't see principal data even inside the same app | Same server checks needed anyway |

**Notes**
- The **Super Admin** can live in the same app (only shows for admin logins) — handy since you work from your phone. Later, the same code can also be published as a **web admin panel** with no extra codebase.
- Separate apps only make sense for a very different user like a **bus driver GPS app** later — and even that can start as a role.

---

## 💡 More ideas from Claude (not requested yet)

| Idea | Why it helps | Size |
|---|---|---|
| **Push notifications** | Absence alerts, leave decisions, fee dues, consent reminders, banners (needed by many features above) | M |
| **Bulk import** (Excel/CSV) | Add hundreds of students/parents at once when a school joins | M |
| **Academic year & promotion** | Close the year, promote students, keep history | M |
| **Student profile** | Admission no., DOB, photo, parents, address, blood group, documents (feeds ID cards) | M |
| **Exam date sheet & report card PDF** | Printable, school-branded report cards | M |
| **Homework submission** | Students upload photos of work; teacher marks done/feedback | M |
| **Study material & quizzes** | Notes/PDFs per subject; auto-graded MCQ tests | M |
| **Parent ↔ teacher messages** | Chat with class teacher during set hours | M |
| **Gate pass / early pickup** | Parent requests, teacher approves, gate sees pass | S |
| **Certificates** | TC, Bonafide, Character certificate PDFs | M |
| **Syllabus tracker, remarks, salary slips** | Teacher productivity | S–M each |
| **Library, expenses, visitor log** | School operations | M each |
| **WhatsApp/SMS alerts** | Reach parents without the app (paid per message) | M |
| **AI helpers** | Ask-your-school data questions, report remarks, question papers, translation | M–L |
| **School groups** | One owner, many branches | M |
| **Hindi / regional language** | Easier for parents and staff | M |
| **Offline attendance** | Poor network areas | M |
| **Data backup & export** | Download school data | S |

---

## 🧪 Phase 1 notes
- Plan prices start at ₹0 — set real prices in **Admin → Plans**.
- Modules still marked **"Coming soon"**: Fees, Online payments, ID cards, Admissions, Gallery.
- Phase 2: banner images use an https link; photo upload, selfies at check-in and the gallery wait for image storage (Cloudinary/R2 account).
- Dates are typed (YYYY-MM-DD) with quick buttons; a calendar date picker can come later.

### F36 · Staff payroll and payslips ✅ `L` — requested 17 Nov
Principal sets each staff member's monthly salary (basic pay, allowances, deductions), prepares a month's payroll, adjusts any payslip for that month (extra payments, extra deductions, unpaid days), locks it, records how each salary was paid (bank, UPI, cash, cheque) and prints payslips. Staff see their own locked payslips in the app. Optional pay cut for absent days from staff attendance. Module `payroll` (top plan). Prangan records payments only; it moves no money.
- App: Me/Home → Payroll (principal), My payslips (teacher, VP, coordinator). Portal: Payroll.
- Payroll is in the principal's Excel backup (6 sheets) and restored only from an unchanged backup; the admin's copy leaves salaries out.
- Not built yet (ideas): mid-month joining/leaving pro-rata · paid vs unpaid leave types · advances/loans ledger · PF/ESI/TDS statutory reports · bank transfer file · yearly salary statement · VP access to payroll.

## ❓ Open questions for Javed
1. **Admin data access (F25):** by default, should Admin see student **names** across schools, or only counts/summaries unless the school allows more?
2. **Subscriptions (F26):** OK with **per student per month** + minimum per school, and bundles Basic / Standard / Premium plus individual add-ons?
3. **Phase 1 order:** F1 multi-school → F12 archive → F3 temp passwords → F13 parents → F24 roles → F25 privacy → F26 subscription engine (modules on/off) → F4/F18 calendar → F5 attendance rules. OK?

## 🔑 Accounts Javed will need when we implement
- **Cloudflare R2** or **Cloudinary** (free tier) — one storage for all images: banners, gallery, ID photos, selfies (F15, F21, F22, F27).
- **Expo** account (free) — only for EAS Update (F16). Builds use GitHub Actions instead.
- Payment gateway (Razorpay etc.) — only for option C of F11, much later.

_Nothing in this file is built until Javed says **"implement"**._

### F37 · Dropdowns instead of sideways-scrolling chips (app) ✅ `S` — requested 23 Nov
Long, growing lists (classes, exams, class & subject, subjects, routes, stops, vehicles, plans, schools) are now a dropdown field that opens a list from the bottom, with a search box past 8 items. Short fixed choices stay as chips but wrap onto new lines instead of scrolling. Component: mobile/src/components/SelectField.tsx.

### F38 · App redesign "Chalk" ✅ `M` — requested 23 Nov
Javed picked direction A · Chalk (with C's grid attendance) from three designs. Calm chalkboard green (#1E4D3F) on a soft paper ground, marigold (#E8A317) from the logo as the one accent; Mukta for text (Hindi + English), Bricolage Grotesque for headlines and numbers — both bundled in the app (mobile/assets/fonts, expo-font plugin in app.json). Logo and name unchanged. Flat white cards with a hairline edge, plain page titles instead of the blue gradient header, green pill tab bar, solid green chips. New login; green "attendance today" card on the principal home and "Your class" card on the teacher home; attendance has a day stepper, a live ring, List / Grid views (remembered per phone) and a sticky save bar; marks has a sticky save bar. Dark mode has its own green palette.

### F39 · Choose the app's look: Chalk, Register or Marigold Night ✅ `M` — requested 23 Nov
Me → Appearance shows the three designs with small previews; the choice is saved on the phone and the app redraws at once. Chalk (default) follows the phone's dark mode; Register is always light (paper and blue ink, P / A attendance rows); Marigold Night is always dark (navy and marigold, attendance opens on the grid). Layout and buttons stay in the same places in every theme. Adds about 0.6 MB of fonts.

### F40 · Teachers can edit student and parent details ✅ `M` — requested 24 Nov, built 24 Nov
Today only the principal, and the VP / coordinator with "Students, teachers & parents" set to edit, can change a student's or parent's details. Javed wants teachers to help:
- **Default:** a class teacher can edit the students of **their own class** (not other classes). The principal can switch this off for the school.
- **Extra teachers:** the principal can give any other teacher (not a class teacher) permission to edit students, and choose which classes (one, several or all).
- **Parent details:** a separate switch per teacher — "can also edit parent details" (name, mobile, relation). Off by default; the principal turns it on.
- **Never allowed for teachers:** deleting or archiving a student, moving a student to another class, resetting student/parent passwords, changing the login ID (admission no. / parent mobile), fees. These stay with the principal / VP.
- Where: Principal → Me → Student data access (app) or Student data access (portal): class-teacher switches + extra access per teacher (all or chosen classes, parent details on/off). Teacher → "Student details" on the Your class card, or More → My students.
- Class teachers can also be allowed parent details with one switch (off by default).
- Every edit by a teacher is written to the audit log (who, which student, which field, old → new) so the principal can check.
- Backend: a per-teacher grant (teacher, scope own-class / class list, can_edit_parent) checked on the student and parent update endpoints; class-teacher default comes from SchoolClass.class_teacher_id.
- Decided 24 Nov: when the class teacher changes, the old teacher loses access at once (access follows the class). Audit log for every teacher edit: yes.

### F40 v2 · Principal lets teachers ADD students and parents too ✅ — 24 Nov night
Javed: the principal must be able to let teachers add and edit students, and add and edit their parents.
- Levels: students **edit** or **add and edit**; parents **no access**, **edit**, or **add and edit**. Class teachers get the school-wide levels for their own class (default: students edit, parents none); any teacher can be given chosen classes with their own levels. The higher level wins where both apply.
- Teacher app → My students: **Add student** (class, name, admission no., roll no., mobile, date of birth) → a temporary password shown once to share; **Add parent** on a student (name, 10-digit mobile, relation) → new parent account with a temporary password, or the child is linked to the parent account that mobile already has.
- Still never for teachers: login IDs, passwords, changing a student's class, removing anyone, fees. The plan's student limit applies. Every add/link/edit is in the activity log ("by teacher"); temporary passwords never are.
- Principal: app Me → Student data access and portal Student data access (level pickers).

### F41 · Activity log for (almost) everything ✅ `M` — requested 24 Nov
Javed: "jahan jahan possible hai wahan audit logs". Every change by staff is now recorded with who, when and the old → new value: people edits, marks (per student), attendance changes (which students flipped), classes and class-teacher changes, subjects, subject teachers, timetable slots, exams, notices/homework, banners, calendar, leave cancel, transport edits and riders, student data access, plus wrong-password sign-ins to real accounts. Already recorded before: fees, payroll, data downloads/imports, settings, privacy, archive.
- Principal: Activity (portal) and Me → Privacy & audit (app) now search, filter by kind and dates, and page back with "Show older".
- Not recorded on purpose: daily staff check-in/out (own register), phone push sign-up, the public sign-up form.

### F42 · Stress test for 1500 people, and the server no longer freezes in a rush ✅ — 25 Nov
- `tools/stress` + workflow *Stress test (QA)* (push to branch `stress`): 1500-person school on TEST, first-day sign-ins, then a morning rush; results on the run page; the people are archived and the school suspended afterwards.
- Fix found by it: a request gate in the API (a few requests worked on at once, the rest wait) so a rush can no longer lock the server up; bigger database pool. API tests TC-B-158…160.

### F43 · Fresh data on DEV and TEST, with a full-size demo school ✅ — 25 Nov
- On their next start DEV and TEST remove every school and all its data once (the platform admin, its password and the plans stay); production never does this. Change `DATA_RESET` in backend/app/reset.py to do it again.
- DEMO01 on DEV and TEST is now full size: 526 people (260 students, 243 parents, 20 teachers, principal, vice principal, coordinator) with a month of attendance, two exams of marks, fees, transport, leaves and payroll. Password demo123. API tests TC-B-161, TC-B-162.

### F44 · Security pass on sign-in, and FAB/footer alignment ✅ — 25 Nov
- Pentested authentication: JWT forging, login enumeration/timing, SQL injection, portal-role and password-change gates all hold. Fixed one real hole — the login rate limit could be bypassed by rotating a forwarded IP header (`cf-connecting-ip`); it's now ignored unless the deploy is actually behind Cloudflare, and the trusted client address comes from X-Forwarded-For's last entry. API tests TC-B-163, TC-B-164.
- Floating "Add" buttons no longer overlap the phone's bottom navigation bar, and the "Update attendance" / "Save marks" bars sit flush at the bottom instead of a bit high. Fixed app-wide in the shared Fab and Screen components.

### F45 · Find your school when signing in (search by name, number or code) ✅ — 7 Dec
Signing in no longer needs the exact school code typed from memory. The login screen's first field is now a **School** search: type three or more characters of the school's name (any part), its code, or its number, pause, and a short list of matches appears; pick one and it shows as "**number- name**" (e.g. `123- Jamiatul Muhsinat`). Search starts only at 3 characters and waits until typing stops (≈400 ms debounce), so it doesn't fire on every keystroke.
- Every school now has a unique **number** as well as its code — admin-assignable (portal → school → **Login number**), shown on the school page as "no. NNN", and auto-assigned (≥3 digits, starting 101) when not set. Backend: new `schools.number` column (schema v12, added in place with a backfill — the project's first in-place column add, idempotent and safe on a fresh DB or rerun), unique. Demo schools are 101 (Green Valley) and 102 (Sunrise).
- New public endpoint `GET /public/schools/search?q=` (no sign-in, rate-limited 90/min, returns at most 8 matches as number/code/name only, suspended schools left out, injection-safe). Typing an exact code or `ADMIN` still signs in directly; the demo buttons and the hidden server field are unchanged.
- Tests: API TC-B-165 (search incl. injection-safety), TC-B-166 (number auto-assign, explicit, duplicate rejected, validation); app e2e TC-A-034 (search by name and number, pick, sign in) + TC-A-002 updated for the new field.

### F46 · Principal stat tiles open the right people tab ✅ — 7 Dec
On the principal home, tapping **Students**, **Teachers** or **Parents** opened the people screen on its default (Teachers) tab, so you had to tap again. Each tile now passes which list it wants (`?role=`) and the people screen opens straight to it.

### QA hardening pass with F45/F46 (7 Dec)
Alongside the two features: full code review of the changes; whole backend suite green with the route gate (184/184); mobile type-check + full app e2e (34/34); portal build + e2e (99/99). Pentest of the new search endpoint and sign-in — SQL injection inert, no field leakage, three-tier login rate limits hold even against IP rotation (account locks after 25 wrong tries from anywhere), JWT forging rejected; no new holes. Stress/performance test with 526 real users on one small instance: within the server's admission limit 500/500 sign-ins + 1000/1000 reads succeed (login p50 ≈1.2 s on a 2-core box, reads p50 ≈0.2 s); an all-at-once burst is shed gracefully with retryable 503s and never crashes, data stays intact. Import and export validated end-to-end: backup workbook complete, merge import dry-run → confirm adds people and returns their logins, re-import is idempotent, bad/corrupt files rejected with a clear 400.

### F47 · Parents are notified when their child's attendance is marked ✅ — 9 Dec
When a teacher **saves** attendance, each affected child's parents get an alert — "**Aarav Kumar was marked present/absent on 9 Dec 2026**" — as a **push notification and an in-app entry** they can scroll back to. The alert fires only on save (never on each tap), and by default only for students whose mark is **new or changed**, so re-saving the same sheet doesn't spam parents (switchable to every student, or absent-only, via `ATTENDANCE_NOTIFY=changed|all|absent`).
- Backend: new `notifications` table (schema v13), `notifier.push_and_store` (stores a row per recipient + fires a background FCM push), wired into `POST /attendance`. New inbox endpoints `GET /notifications` (items + unread count) and `POST /notifications/read`.
- App: a **bell with an unread badge** on the parent home opens a **Notifications** inbox (attendance alerts & updates); opening it clears the badge.
- Tests: API TC-B-167 (alert on save, changed-only no-repeat, flip re-alerts), TC-B-168 (inbox list/unread/mark-read, isolation between parents); app e2e TC-A-036 (teacher marks → parent sees badge + inbox alert); access-matrix updated.

### F48 · Posts button reads "Add new" on every tab ✅ — 9 Dec
On the teacher Posts screen (tabs All / Mine / Homework / Notices) the button always said "New homework". It's now a generic **"Add new"** (the composer still lets you pick homework or notice). App e2e TC-A-022 updated.

### Checks with F47/F48 (9 Dec)
Backend suite green with the route gate (186/186); mobile type-check clean; full app e2e green (35/35). Performance test against a 500-person school with 200 people using it at once: within the server's admission capacity all 199 sessions succeed with 0 errors (login p50 ≈2.2 s on a 2-core box, reads p50 ≈1.1 s, attendance save p50 ≈190 ms), and the attendance saves fanned out **357 notifications to all 119 linked parents** with the server log clean and data intact; an all-at-once 200 burst is shed gracefully with retryable 503s and never crashes.

### F49 · Three fixes: no exam-name blink, unsaved marks kept, settable check-in distance ✅ — 9 Dec
Three issues Javed hit while using the app:
- **Exam-name field no longer blinks.** On the principal's Classes screen, each keystroke while naming a new class/subject/exam re-mounted the panel behind the sheet and replayed its entrance animation (a visible flash). The panel was a component defined *inside* its parent, so it was re-created on every render; it's now hoisted to module scope and stays put while you type.
- **Half-entered marks survive leaving the screen.** A teacher who filled in some marks and switched tabs before saving lost them (the screen unmounts). Unsaved marks are now cached on the **phone itself** (AsyncStorage), keyed per teacher + exam + class + subject; returning to the screen restores them with a *"Restored your unsaved marks from this device"* notice and a **Discard** button. The draft is written ~½ s after each change, cleared on a successful save or Discard, and ignored if older than 7 days. App e2e TC-A-037.
- **Principal can set the check-in distance from 5 m to 1 km.** The staff check-in radius was effectively fixed around 150 m and the floor was 50 m. The principal now types any distance between **5 m (tight) and 1000 m (1 km)** in Me → School location, with quick-pick chips (5 m … 1 km) alongside; out-of-range values are refused in the field and by the API (`radius_m` now `ge=5, le=1000`; bulk-import bound aligned to 5–1000 m). Backend test TC-B-125 extended.
- Also folded in: the **"Save marks" / "Update attendance" / "Add new"** bars now sit flush above the bottom tab bar inside the tabs (the safe-area inset was being counted twice there), matching the earlier app-wide fix for pushed screens.

### Checks with F49 (9 Dec)
Backend suite green with the route gate (186/186); mobile type-check clean; full app e2e green (36/36, incl. new TC-A-037). No QA/TEST promotion this round — committed to `dev` only.

### F50 · Academic session & year-end promotion 📝 `L` — requested 10 Dec
Raised by Javed while prepping production: today Prangan has **no concept of an academic session (year) for students**, and no promotion/rollover anywhere (confirmed across backend, portal, app — only fee receipt numbers and leave allowances are year-aware). A student is tied directly to a class (`users.class_id`); attendance, marks and exams are stored against a class + date with no session boundary. So when a school year ends, nothing happens automatically:
- Students stay in their current class — moving them up is fully manual (edit each student, or re-import the Excel template). No bulk "promote Class 5 → Class 6".
- Last year's attendance and marks keep accumulating on the same student. (The dashboard attendance % is a rolling recent window, so the headline number isn't polluted, but full history and old exams/marks mix with the new year's.)
- Final-class leavers (e.g. Class 10) aren't handled — the principal archives them by hand (soft delete keeps history).
- Fees already reset receipt numbering per year (`receipt_counters`, "2026-27").

**Not a launch blocker** (launching mid-session), but **needed before the next year-end rollover** (~Mar–Apr for most Indian schools); a real school will expect it. Proposed shape:
- Introduce an **academic session** (e.g. 2026-27) and tag attendance/marks/exams to it, so each year is cleanly separated and prior years stay viewable as history.
- A **"Promote students"** tool: bulk-move a class's students to the next class, mark the final class as passed-out/archived, and start the new session with a clean attendance/marks slate.
- Decide migration for existing data (treat all current records as the current session). Likely a schema change + new endpoints + a principal screen; portal parity.

### F51 · Default plans match the website: Basic / Pro / Premium ✅ — 10 Dec
The plan engine (F26) already lets the super-admin create plans, assign one per school, switch anytime, and override modules/price/discount per school — and features are genuinely gated by the plan's modules (`require_module`). The seeded defaults just didn't match the new website, so they've been updated (`DEFAULT_PLANS`):
- **Basic** — `core` · ₹15/student/mo. Delivers attendance + **parent alerts** (these are core, never module-gated, so Basic gets them), marks, timetable, homework, notices, calendar. Principals, teachers, students & parents.
- **Pro** — core + extra_roles, communication, leaves, fees, payments, transport, staff_attendance, payroll, admissions · ₹25/student/mo. Adds the office suite **and Vice Principal & Coordinator roles**.
- **Premium** — every module (adds id_cards, gallery) · ₹40/student/mo. Plus the non-module value: multi-branch, branding, data export, SLA.
- Website copy corrected to match: Basic lists four roles (not "all 5"); VP & Coordinator now shown under Pro.
- `DEFAULT_PLANS` seeds a **fresh** database. For existing DEV/TEST/PROD, a **guarded one-time migration (schema v14)** now aligns the plans on the next deploy: it renames Standard→Pro (same row, so schools stay assigned) and sets Basic ₹15 / Pro ₹25 / Premium ₹40 — but **only for plans still at their original ₹0 placeholder definition**. Any plan the Admin has edited (different modules or a non-zero price) is left exactly as set, so a live school's billing never changes unexpectedly. Idempotent. Tests `test_api.py` (plan names) and `test_payroll.py` (new TC-B-169 for the migration) updated.

### Checks with F51 (10 Dec)
Backend suite green with the route gate (187/187, incl. new TC-B-169).

### F52 · Off-site daily backups to Cloudflare R2 ✅ `M` — requested 10 Dec
Automated off-site backups to Cloudflare R2 (S3-compatible, free tier, zero egress), chosen over AWS S3 (R2's free tier is permanent; AWS's expires). Two things run from one daily trigger:
- **Per-school Excel** — reuses `export_workbook(db, school, "backup")`; uploaded to `<school_code>/Prangan-Backup-<code>-<ts>.xlsx`, **newest 10 kept** per school (`BACKUP_KEEP`).
- **Whole-database snapshot** — a portable logical dump (a `.zip` of one NDJSON per table + a manifest; works on Postgres and SQLite, no external tools, handles dates/decimals/blobs); uploaded to `_database/Prangan-DB-<ts>.zip`, **newest ~30 kept** (`DB_BACKUP_KEEP`, ≈ one month of daily runs).
- Trigger: `POST /ops/backup/run?what=all|schools|db`, protected by a secret (`BACKUP_TRIGGER_KEY`, as `?key=` or `X-Backup-Key` header) — fired daily (~3 AM IST) by cron-job.org / the keep-warm Worker, not a user login. No-op (503) until R2 env vars are set, so local/dev/test run without it. `boto3` imported lazily; added to requirements.
- **Config (server env, never committed):** `R2_ENDPOINT` (or `R2_ACCOUNT_ID`), `R2_ACCESS_KEY_ID`, `R2_SECRET_ACCESS_KEY`, `R2_BUCKET`, `BACKUP_TRIGGER_KEY`. Bucket must be **private** — dumps contain password hashes & student PII.
- Tests: TC-B-170 (auth/503), TC-B-171 (per-school foldering + DB snapshot), TC-B-172 (keep-10 rotation), TC-B-173 (DB keep-N rotation), using an in-memory fake R2.

### Checks with F52 (10 Dec)
Backend suite green with the route gate (191/191, incl. new TC-B-170…173).

### F53 · Two in-app fixes: forms explain why they won't save, Notices button matches the tab ✅ — 12 Dec
Two things Javed hit while using the app:
- **Add/edit person forms no longer fail silently.** "Create account" / Save did `if (!valid) return haptic.error()` with no message, so a blocked submit looked like "nothing happened but a buzz" and the failing field (often the name at the top or the password at the bottom, scrolled off-screen) was never named. A blocked submit now shows a **toast naming the exact problem** (full name, admission no., class, email, date-of-birth format, or the temporary-password rule: ≥6 chars and not equal to the login ID) and still buzzes. Applied to the principal People form (`PersonSheet`) and all three teacher my-students forms (edit, add student, add parent).
- **Notices add-button matches the selected tab.** The principal Notices FAB was hard-coded "New notice", so the Homework tab still showed "New notice". It's now the generic **"Add new"** (teacher Posts already used it), and `PostComposer` gained an optional `defaultKind` so composing from the Homework tab opens on Homework. Every other FAB audited — the rest are single-purpose (Add student, Add school, New plan, Record payment, …) with no filter to mismatch.
- Mobile tsc clean. Committed to `dev` on 12 Dec.

### QA green on a Sunday — date-robust tests (12 Dec)
The two F53 fixes are mobile-only and their CI run went red not from them but from **two date-fragile tests** that only fail when CI runs on a Sunday (IST), which this run did. Both fixed so the suite is green on any day; no product code changed:
- **Backend `TC-B-005` (working days & holidays).** The test made today a holiday and asserted the attendance reason read "Test holiday", but on the default Sunday weekly-off the reason correctly reads "Weekly off" (a weekly off takes precedence over a same-day holiday — unchanged, correct behaviour). The test now makes today a working day first, so the holiday reason is unambiguous, and restores Mon–Sat at the end.
- **App e2e attendance (`TC-A-008…012`).** A teacher can mark only *today*, and only on a school day, so there is nothing to mark on a Sunday/holiday. The `sheet` fixture now **skips** in that case (matching how the staff check-in tests in `test_80` already handle a closed day) instead of failing CI.
- Result: backend 191/191 green; app e2e green (attendance skipped only when the day is closed). dev → test (QA) promoted. Prod (main) untouched.

### Security re-check with F53 (12 Dec)
No new pentest cycle was warranted: **no backend/server code changed** since the 10 Dec SEC-001 pass (`git diff` backend/app empty). The F53 changes are client-side only — validation toast *messages* (field names like "full name"/"admission no.", no data values or secrets) and a button label — adding no endpoints, no auth/token paths and no data-access changes. The SEC-001 findings therefore still stand for this cycle. See docs/security-review.md.

### F54 · Notice/Homework expiry + auto-archive ✅ — 26 Dec (dev → TEST/QA)
Notices and homework gain an optional **expiry date**; they are **auto-archived (reversible, not deleted) the day after** it, in school-local time. Backend: `posts.expires_on` (schema v15, additive in-place column add); `autoarchive.archive_expired_posts` runs on the daily `/ops/retention/run` trigger and the admin "Run cleanup now" — **decoupled from the retention on/off switch** (it's a product feature, always live; `?dry_run=true` only for testing). Carried in the Excel backup (Notices sheet `Expires on`, export+import). Portal + app composers get an "Expires on" field; portal shows an "Expires" badge. Prod note: auto-archive only fires once the daily ops scheduler is wired. Tests TC-B-178, portal TC-P-020.5.

### F55 · Notifications expansion ✅ — 26 Dec (dev → TEST/QA)
Reused the F47 notifier (in-app inbox + push) for three more events, each env-gated (default on): **notice/homework posted** → the class (or whole-school) students + their parents (`POST_NOTIFY`); **fee rollout / monthly generate** → affected students' parents (`FEE_NOTIFY`); **leave approved/rejected** → the applicant (`LEAVE_NOTIFY`). No new endpoints or UI (the F47 bell/inbox surfaces them). Still open: results-published and consent/poll reminders. Tests TC-B-180/181/182.

### F56 · Biometric authentication (fingerprint / Face ID) 📝 `M` — requested 26 Dec (near-future)
Let users **unlock Prangan with their device biometric** (fingerprint / Face ID, with device-passcode fallback) instead of typing their password on every app open.

- **How it works:** after a normal school-code + login-id + password sign-in, the user opts in to "Unlock with biometrics" (Me → Security, per device). The session token (already in `expo-secure-store`, F40 v2) is kept behind the device biometric; on next open, a biometric prompt restores the session — no password re-entry.
- **Not a new server credential:** biometric only unlocks the locally-stored token on that device. The server still authenticates by password only, so this adds **no new attack surface server-side**. The token stays subject to the existing pw-stamp invalidation (a password change/reset clears it everywhere).
- **Tech:** `expo-local-authentication` (fingerprint / Face ID / passcode fallback). Needs a **dev build** (native module) — not available in Expo Go. Android-first (fingerprint/face), iPhone (Touch ID / Face ID) when iOS ships.
- **Fallbacks & edges:** no biometric enrolled → option hidden; biometric fails/cancelled → fall back to password; on logout or token invalidation the stored token is wiped; optional auto-lock after inactivity. Never store the password itself — only the token.
- **Scope:** all roles, per-device opt-in. Mostly a client feature; little/no backend change.
- **Possible extension (separate):** biometric-gated staff check-in on top of the GPS geofence (F22).

### F57 · Excel import — upfront validation hardening ✅ — 26 Dec (dev → TEST/QA)
Every row is checked and the full list of problems shown **before anything is saved** (Merge/Replace + all-or-nothing preview unchanged). Added: **length** errors aligned to the DB columns (no more silent truncation — Name 120, Address 500, Email 200, Class 40, Subject 60, Exam 80, Title 200, etc.); **character-set** — any language's letters allowed (Hindi/Devanagari welcome) but **control/invisible characters rejected** (`people.text_issue`); fuller **required-field + allowed-value** coverage across Students/Staff/Parents/Classes/Subjects/Exams/Holidays/Notices. The **"Read me" sheet** (first tab) now has a per-field rules section (required, allowed values, max lengths, formats). Import cap is **20,000 people/file**, also bounded by the plan's `max_students`. Tests TC-B-183/184/185 + portal Playwright TC-P-022 (fixture `bad_import.xlsx`).

### F58 · Excel import — marked-up error file + every-column reporting + structural guards ✅ — 26 Dec (dev → TEST/QA)
When a checked file has problems, the user can now **download a marked-up copy** of their own workbook: each sheet that has errors gets a red first column, one cell per row spelling out exactly what's wrong in that row. They fix the rows in place and re-upload — the import **ignores that column** whether they keep or delete it (reader strips a leading ⚠ marker). Every **bad column in a row is reported at once** (not one problem per re-upload): role-independent checks (name, phone, email, address, DOB, blood group, class, roll no., parent) run before login resolution, which only blocks the row's save. **Stress-safe:** a 50k-problem cap keeps even a wholly-broken 20k-row file inside the 512 MB server (with a "showing the first N" notice); verified with a 3,000-row all-bad file (every row flagged, ~1.7 s). Friendlier empty/"no sheets" message; unknown extra columns are warned, not failed. Verified at the ceiling with max-length cells + Hindi (Devanagari) names (preview 4,000 + committed import). Tests TC-B-186/187/188/189 + portal Playwright TC-P-023.

### F56 · Biometric staff attendance — Phase 1 (phone mode) ✅ — 27 Dec (dev → TEST/QA)
School-wide **source** set by the principal: **off** / **phone** (face/fingerprint + the existing geofence) / **scanner** (shared office station — Phase 2, setting reserved). In **phone** mode each staff member registers **one** device from the app; the **principal approves** it (one active device per staff). At check-in/out the phone signs a short-lived **single-use challenge** with a key held in the phone's secure hardware; the server stores **only the public key** (ed25519/ecdsa-p256), so a database leak can't forge a punch. The challenge is burned and committed before verification, so a failure elsewhere in the punch can't replay it. Reuses the existing geofence + mock-location defence. `BIOMETRIC_MOCK` gate (dev/QA only) lets the flow be exercised without hardware signing.
- Backend: `SchoolPrefs.biometric_source` + `staff_devices` (migrate v16); `app/routers/biometric.py` (settings, register/my-device/challenge, principal list/approve/revoke); check-in/out enforcement. Tests TC-B-190..194.
- Portal: Staff attendance → **Location & biometric** tab — source selector + pending/active device approvals. Test TC-P-024.
- Mobile: injectable `BiometricSigner` (mock for dev/QA; the real hardware signer is wired in the dev/EAS build, which CI can't verify), staff enrol card, signed check-in.
- **Phase 2 (done, 27 Dec):** shared office **scanner** station — see F56 Phase 2 below. The phone's **hardware signer** still needs the dev/EAS build to be exercised on a real device.

### F56 · Biometric staff attendance — Phase 2 (shared scanner station) ✅ — 27 Dec (dev → TEST/QA)
The office **station** option is now live. The station client authenticates to the server with a key the principal issues **once** (we store only its SHA-256 hash); the station's vendor SDK matches fingerprints **locally** and sends the server a template **reference** — no raw biometrics ever reach us. A scan maps the reference to the enrolled staff member and records a **check-in**, then a **check-out** on the next scan (no geofence — the station is the presence proof). Scans work only when the school's source is **scanner**, only with a valid non-revoked key, and only for that station's own school.
- Backend: `biometric_stations` + `biometric_enrolments` (migrate v17); `X-Station-Key` auth; `/biometric/station/enrol` + `/scan` (station-key); principal `/biometric/stations` (create/list/revoke, key shown once) + `/biometric/enrolments` (list/remove). Tests TC-B-195..198.
- Portal: Location & biometric tab (scanner mode) — add/remove stations with a one-time key banner, and the enrolled-staff list. Test TC-P-025.
- Still pending: the real vendor **station client** (the app that captures fingerprints and calls enrol/scan) and the phone **hardware signer** — both need real hardware/a dev build to validate.

### F59 · New plans ₹50 / ₹80 / ₹100, biometric off on production, website refresh ✅ — 30 Dec (dev)
Requested by Javed on 30 Dec. Decisions: prices per student a month (the portal's existing unit), **no minimum bill**, the 3 live schools move to the new prices, unbuilt modules are not shown, biometric attendance comes off production, the name stays Prangan. Demo video on hold.
- **Plans** (`DEFAULT_PLANS`): **Basic ₹50** = core + communication + leaves · **Pro ₹80** = + fees, transport, staff attendance (GPS), extra roles (VP, Coordinator, Accountant) · **Premium ₹100** = every module (adds payroll). Migration **v20** sets these modules and prices on the plans named Basic/Pro/Premium even if the Admin edited them (his decision), leaves each plan's minimum, Admin-made plans and a school's own hand-set price untouched. Tests TC-B-169 (updated), TC-B-212.
- **Unbuilt modules hidden:** `payments`, `id_cards`, `admissions`, `gallery` stay valid keys but are left out of `module_names` (school) and `/admin/modules` (plan form), so no screen lists them.
- **Biometric switch:** `BIOMETRIC_ENABLED=1/0`; unset = on for `APP_ENV` dev/test, off elsewhere (so PROD is off). While off: check-in/out ignore the stored source, `GET /biometric/settings` answers `{"source":"off","enabled":false}` (older app builds hide their cards), every other `/biometric` endpoint is 404, `/staff-attendance/settings` reports `biometric_enabled`. Portal Staff attendance tab reads "Location" and hides the biometric card. Stored devices/stations/source are kept. Test TC-B-211.
- **Website (English only since 30 Dec, Hindi switch removed on Javed's ask):** new Plans section, Accountant role tab, features for alerts, payroll and payslips, PDF receipts, notice end dates, Excel error file; FAQ price answer; new screenshots from the demo school (Chalk design) — principal, teacher, parent, student, accountant; old unused shots removed.


### F60 · Photos up to 10 MB, banner preview, size warnings ✅ — 1 Jan 2027
Photos up to 10 MB upload at full quality (the photo as taken is kept privately; the app shows a sharp WebP copy at twice its on-screen size). Over 10 MB is refused with a clear message. Banners are 12:5 everywhere; the portal and app show exactly how the chosen people will see the banner and its pop-up, with "whole photo" (soft blurred edges) or "fill" and then Cancel or Publish. Before upload, a photo whose shape or size won't fit its spot gets a warning with Cancel or Upload anyway. Memory-safe on the small server (reduced-scale JPEG decoding, one photo processed at a time, at most 3 uploads in at once).

### F61 · Banner service: auto-archive expired banners 📝 `M` — requested 31 Dec (later)
Javed: once a banner's "Show until" date has passed, archive it automatically (today it only stops showing). Suggested with it: remove the unused photo copies (the fit/fill version not chosen, and photos uploaded but never published) and an expired banner's photos after a grace period; an optional crop step where the principal drags to choose the part of the photo to keep.
