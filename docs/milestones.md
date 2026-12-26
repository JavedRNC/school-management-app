# Prangan — Milestones (consolidated worklist)

> Collected list of everything planned, so we can prioritize and work through it together.
> **Living doc** — update status as items move. Pairs with `context.md` (working state) and `features.md` (full backlog).
> Status: 📝 planned · 🔎 awaiting decision · 🚧 in progress · ✅ done · ⏰ time-sensitive
> _Created 26 Dec 2026._

---

## M1 · Production launch (highest priority)

| # | Item | Status | Notes / dependency |
|---|---|---|---|
| 1.1 | Promote `test → main` (prod deploy of the retention/backup/Maintenance line) | 🔎 | Needs Javed's explicit "deploy to prod" |
| 1.2 | Prod env: set `RETENTION_TRIGGER_KEY`, confirm R2 creds (R&W token), set `ADMIN_PASSWORD` | 📝 | Do with/just before 1.1 |
| 1.3 | Add daily `POST /ops/retention/run` to the external scheduler (after the backup call) | 📝 | Until wired, retention is inert (safe) |
| 1.4 | Flip retention ON in prod (portal Maintenance → Preview → turn off report-only) | 📝 | Ships OFF + dry by default |
| 1.5 | Remove public demo accounts: `SEED_DEMO=0` on prod **+** remove app demo cards | 🔎 | App-card removal needs a new release; delete existing DEMO01 if present. Recommended |
| 1.6 | Create 3 test schools in prod — **setup** via Excel (done); **history** via seed script | 🔎 | Excel files delivered; history needs a seed script (route TBD) |
| 1.7 | Google Play production: ≥12 testers active 14 continuous days → re-apply → upload AAB | ⏰ | Count had dropped to 11; slowest track — start now |
| 1.8 | Prod smoke test (login per role, key screens) after deploy | 📝 | After 1.1 |

## M2 · Infrastructure & scaling

| # | Item | Status | Notes |
|---|---|---|---|
| 2.1 | **Containerize the app (Dockerfile)** | 📝 | Cheap + reversible; runs same on Render, makes AWS move trivial. The portability hedge |
| 2.2 | Move to a closer region | 📝 | Render+Neon → **Singapore** (closest they offer; no India region). AWS → **Mumbai** (only India-local option) |
| 2.3 | Upgrade off free tier (no cold starts) when onboarding real schools | 📝 | **Render Standard ($25, 1 CPU) + Neon Launch (~$19) ≈ $44/mo runs 10 schools × 800 with 2 yr data.** Scale to Pro ($85, 2 CPU) or 2× Standard only if morning-rush 503s appear. Dev/test stay free. |
| 2.3b | Keep-warm pinger (cron-job.org / Worker) | ✅ exists | Prevents free-tier sleep (cold starts), **but not a CPU substitute** — free = 0.1 CPU, the rush collapses (proven in stress test). On a paid always-on instance it's only needed as the daily backup/retention job trigger. |
| 2.4 | **Image storage for schools** (student/teacher/staff photos, ID cards, gallery) | 📝 | **Use Cloudflare R2** (free egress, already in use) + client-side compression + per-plan quota |
| 2.5 | CDN (Cloudflare, free) in front of portal + website | 📝 | Static assets fast globally |
| 2.6 | Connection pooling confirmed (Neon built-in; AWS → RDS Proxy/PgBouncer) | 📝 | Needed as concurrency grows |
| 2.7 | Terraform IaC (whichever platform) | 📝 | Render+Neon have providers; AWS most mature |
| 2.8 | *(Future)* AWS migration: VPC-light, ECS Fargate/EC2 + RDS (Mumbai) + R2 + CloudFront | 🔎 | Only when India-latency needed or at real scale; data side is low-risk (Postgres→Postgres, stateless app). Write `docs/aws-migration.md` runbook first |

**Infra decisions recorded (26 Dec):** target ~10 schools × 800 students (~16k accounts) — not "big data"; the app already serves this on a 2-core box. Biggest "feels-soft" levers = region/latency + no cold starts + CDN, not vendor. Render+Neon cheaper now; AWS cheaper at large scale (reserved + Graviton) but more ops. India-region only on AWS (Mumbai) — Render/Neon top out at Singapore. Images → R2. At ₹20/student/mo, infra is <10% of revenue at every scale, so optimize for latency + ops bandwidth, not squeezing infra cost.

**Capacity (26 Dec):** the real limit is **bcrypt login CPU at the morning rush**, not data volume. Storage for 10 schools × 2 yr ≈ ~2–3 GB (trivial; retention keeps notifications/audit bounded). Per-tier: Free+keep-warm ≈ 1–2 light schools only; Starter (0.5 CPU) ≈ 3–5; **Standard (1 CPU) + Neon Launch ≈ 5–15 schools — 10×800 fits comfortably for normal staggered use**; Pro (2 CPU)/2× Standard ≈ 10 with headroom → 20–30. Token caching (rare re-logins) + the admission gate (graceful 503, never crashes) + staggered school start times raise real capacity well above the synchronized-spike number.

## M3 · Features (from `features.md` backlog)

| # | Item | Status | Notes |
|---|---|---|---|
| 3.1 | Notifications expansion | ✅ on QA (partial) | Built: notice/homework posted, fee rollout+generate, leave decisions (env-gated). Still open: results-published, consent/poll reminders |
| 3.2 | Notices & Homework expiry + auto-archive (day after expiry) | ✅ on QA | schema v15; prod auto-archive fires once the daily `/ops/retention/run` scheduler is wired (M1.3) |
| 3.2b | Receipt verify-QR | 🚧 NEXT | Deferred from the Dec-26 batch; new public `/public/receipt/verify` + signed token + QR on receipt — build + review in isolation (new unauthenticated surface) |
| 3.3 | WhatsApp Business support | 🔎 | Plan in `docs/whatsapp-business-plan.md`; awaiting §9 decisions |
| 3.4 | **F50 Academic session & year-end promotion** | ⏰ | Needed before next year-end rollover (~Mar–Apr) |
| 3.5 | F21 Digital ID cards (photo + QR) | 📝 | Needs image storage (2.4) |
| 3.6 | F23 Admissions & enquiries | 📝 | — |
| 3.7 | F27 Photo gallery | 📝 | Needs image storage + quotas (2.4) |
| 3.8 | F11-C Online payment gateway (Razorpay/Cashfree) | 📝 | Per-school KYC; ~2%/txn |
| 3.9 | Fee follow-ups: late-fine rule, logo + verify-QR on receipts | 📝 | Inside built F10 |
| 3.10 | Payroll follow-ups: pro-rata, PF/ESI/TDS, bank file, VP access | 📝 | Inside built F36 |
| 3.11 | Biometric authentication (fingerprint / Face ID unlock) | 📝 near-future | Client feature (expo-local-authentication); unlocks the locally-stored token, no new server surface. Needs a dev build. See features.md F56 |

## M4 · Monetization / ops

| # | Item | Status | Notes |
|---|---|---|---|
| 4.1 | Set real plan prices in Admin → Plans (Basic ₹15 / Pro ₹25 / Premium ₹40 defaults) | 📝 | — |
| 4.2 | Play Store direct-deploy pipeline (service account + `upload-google-play`) | 📝 | **Next milestone Javed named**; automate AAB to a track, keep prod submission manual |

---

## Suggested order (for discussion)
1. **M1 (launch)** — demo removal + test schools + prod cutover, then the Play Store 12-tester/14-day clock (start immediately, it's the slowest).
2. **M4.2** — Play Store deploy pipeline (your named next milestone).
3. **M2.1 + 2.4** — Dockerfile + R2 image storage (both cheap, unblock features + de-risk future migration).
4. **M3.4 (F50)** — academic session/promotion, the only time-boxed feature.
5. Then pick from M3 features (several need image storage from 2.4) and decide M2 region/scale as real schools onboard.

_Nothing here is built until Javed says "implement" / "proceed" for that item._
