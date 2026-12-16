# WhatsApp Business Support for Prangan — Plan for Decision

**Status:** Draft for Javed to read and decide. Nothing here is built yet.
**Date:** 2026-12-16

---

## 1. Why WhatsApp at all

Parents in India open WhatsApp many times a day. They do **not** reliably open a school app, and they ignore most SMS. So the single biggest lever for "did the parent actually see it" is pushing the important Prangan notifications to WhatsApp as well.

This is **not** about replacing the in-app notifications we already have. It is an **extra delivery channel** layered on top of them:

```
Event happens (attendance marked, fee due, notice posted)
        │
        ├──▶ in-app notification   (already built, free)
        ├──▶ push notification     (planned, free)
        └──▶ WhatsApp message      (this plan, costs money per message)
```

WhatsApp is the most expensive channel, so we use it only for messages that genuinely need to be seen.

---

## 2. What we would send on WhatsApp (and what we would NOT)

Map to events Prangan already produces. All of these are **"Utility"** messages in WhatsApp's terms (transactional, triggered by a real event) — this matters a lot for cost (see §6).

**Good fit (send on WhatsApp):**
- Absent/late attendance alert to parent ("Aarav was marked absent today")
- Fee due / fee overdue reminder
- Fee payment received confirmation
- Exam result / report card published
- Urgent notice from the school (holiday declared, early closure, emergency)
- Homework assigned (optional — can be noisy; make it per-school opt-in)

**Bad fit / avoid:**
- Marketing or promotional blasts (expensive, needs separate consent, risks the number being blocked)
- Routine low-value notifications (every tiny update) — keep those in-app only
- Two-way chat/support with parents in v1 (big scope; see §8 phasing)

---

## 3. The key technical fact: this needs the WhatsApp Business *Platform*, not the app

There are three different "WhatsApp Business" things. Only one works for a SaaS that sends to thousands of parents:

| Option | What it is | Fit for Prangan |
|---|---|---|
| WhatsApp Messenger | Personal app | ❌ No |
| WhatsApp Business **App** | Free app for a small shop, one phone | ❌ Can't automate, can't scale, manual |
| WhatsApp Business **Platform** (Cloud API) | Meta's official API for programmatic sending | ✅ **This is what we need** |

To send automated messages you must use the **Cloud API**, with **pre-approved message templates**, to users who have **opted in**.

---

## 4. Two ways to connect to the Cloud API

### Option A — Direct Meta Cloud API
- Integrate directly with Meta's Graph API.
- **Pro:** No per-message markup from a middleman — you pay Meta's rates only.
- **Con:** You handle Meta Business verification, phone-number setup, template submission, webhooks, error handling, retries, and opt-in tracking yourself. More engineering + ops.

### Option B — A BSP (Business Solution Provider)
Providers that sit on top of the Cloud API: **Interakt, Gupshup, AiSensy, Wati, 360dialog, Twilio**, etc.
- **Pro:** Faster setup, dashboards, template management UI, often help with Meta verification, sometimes a free tier.
- **Con:** Monthly platform fee and/or a markup on each message on top of Meta's rate.

**My recommendation:** Start with a **BSP** (likely **360dialog** or **Interakt** for India — 360dialog is known for passing through Meta rates with a flat monthly fee rather than a per-message markup). It removes weeks of plumbing work. We can migrate to direct Cloud API later if volume makes the fee worth cutting. Decision is yours — see §9.

---

## 5. What is required before a single message can go out

1. **Meta Business Account** + business verification (can take a few days; needs business documents).
2. **A dedicated phone number** for WhatsApp (cannot already be on the normal WhatsApp app). One number can serve many schools, or each school can have its own (see §7).
3. **A verified display name** (shown to parents).
4. **Approved message templates** — every automated/first-contact message must be a template Meta approved. Approval usually takes minutes to a day. Templates have fixed structure with variables, e.g.:
   > "Dear {{1}}, your child {{2}} was marked *absent* on {{3}}. — {{4}}"
5. **Opt-in from each parent** — Meta requires you record that the parent agreed to receive WhatsApp messages. We collect this at parent onboarding (a checkbox/consent in Prangan) and store the timestamp + source.

---

## 6. Cost (India, 2026) — read this carefully

Meta switched from per-*conversation* to **per-*message*** pricing on **1 July 2025**. You now pay for **each delivered template message**, and the price depends on the **category**:

| Category | What it's for | Approx India rate (per delivered msg) |
|---|---|---|
| **Utility** | Transactional: attendance, fees, results, confirmations | **~₹0.11 – ₹0.22** |
| **Authentication** | OTP / login codes | ~₹0.14 – ₹0.20 |
| **Marketing** | Promotions, offers | **~₹0.78 – ₹1.09** (≈5–7× utility) |
| **Service** | Replies within a parent-initiated 24h window | **Free** |

Two critical takeaways:

1. **Almost everything a school sends is Utility, not Marketing.** Getting templates categorised correctly as Utility saves roughly **5–7×** on cost. This is the single biggest cost lever and is worth getting right at template-submission time.
2. **Total cost = Meta's per-message charge + the BSP's fee** (if we use a BSP). Online calculators usually show only the Meta part.

### Rough monthly estimate (one mid-size school)
Assume a school with ~800 students, and we send:
- Attendance-absent alerts: realistically ~60 absences/day × 22 school days ≈ **1,320/mo**
- Fee reminders: ~800 × 1/mo ≈ **800/mo**
- Results/notices: ~2,000/mo

≈ **~4,000 utility messages/month**. At ₹0.15 avg → **~₹600/month** in Meta charges per school, before BSP fees. Marketing blasts would multiply this, which is why we avoid them.

> These are planning estimates from public 2026 rate cards; actual rates vary by BSP and change (Meta announced further pricing updates for Aug 1 and Oct 1, 2026). We'd confirm exact numbers with the chosen BSP before launch.

### Who pays?
A decision for you (§9). Options:
- **School pays** (bill it to them, or add it to their plan tier) — recommended, since cost scales with their student count.
- **You absorb it** as a premium feature — risky, cost grows with every school.
- **Hybrid** — a monthly message quota included in the plan, overage billed.

---

## 7. How it fits into Prangan (architecture)

The clean way, reusing what exists:

1. **New channel in the notification layer.** We already have a notification pipeline. Add WhatsApp as one more delivery target that reads the same events. No new "notification logic" — just a new sender.
2. **A `whatsapp_outbox` table** — every outbound message queued with status (pending/sent/delivered/read/failed), so sending is async, retriable, and auditable. Never block a request on a WhatsApp API call.
3. **A background worker** drains the outbox and calls the Cloud API / BSP, respecting rate limits.
4. **Per-school config** (admin portal, like the Maintenance page we just built): on/off, which event types go to WhatsApp, the sender number/BSP credentials, monthly cap.
5. **Opt-in storage** on the parent/guardian record (consent flag + timestamp + source).
6. **Delivery webhooks** update the outbox status (delivered/read/failed) so admins can see what actually reached parents.

**Number strategy:** Simplest to start = **one shared Prangan number** for all schools (cheaper, one verification). Downside: parents see "Prangan" not their school's name (though the template body names the school). A per-school number is more branded but much more setup and cost per school. Recommend **shared number in v1**, per-school number as a paid upgrade later.

---

## 8. Compliance & risk (don't skip)

- **Opt-in is mandatory.** Sending without recorded consent gets the number quality-rated down and eventually **blocked** by Meta. We must gate every send on a stored opt-in.
- **Quality rating & messaging limits.** Meta rates your number (Green/Yellow/Red) based on how parents react (blocks/reports). Too many complaints throttles or bans the number. Keeping to Utility messages that parents expect protects this.
- **Template approval** can be rejected; we keep templates factual and transactional.
- **Opt-out.** Parents must be able to stop messages; we honour it and stop sending.
- **Data.** Parent phone numbers go to Meta/the BSP — worth a line in the school's privacy policy.

---

## 9. Decisions I need from you

1. **Scope for v1** — which message types? (My suggestion: attendance-absent + fee reminders + urgent notices only, to start.)
2. **Build path** — BSP (faster, recommend 360dialog/Interakt) or direct Meta Cloud API (cheaper at scale, more work)?
3. **Number** — one shared Prangan number, or per-school numbers?
4. **Who pays** — school / you / hybrid quota?
5. **Two-way?** — v1 outbound-only (recommended), or do you also want parents to be able to reply/chat?

---

## 10. Suggested phasing

- **Phase 0 (decide):** You answer §9. I confirm live rates with the chosen BSP.
- **Phase 1 (foundation):** opt-in capture in Prangan, `whatsapp_outbox` + worker, one shared number, one BSP wired, 2–3 approved Utility templates (attendance, fee, notice). Per-school on/off switch in the admin portal.
- **Phase 2 (scale):** more templates (results, payment confirmation, homework), delivery-status dashboard, monthly caps/billing, opt-out handling.
- **Phase 3 (optional):** per-school numbers, two-way parent chat/support, marketing templates (separate consent).

---

### Bottom line
It's very doable and fits neatly onto our existing notification system. The main choices are cost-ownership and BSP-vs-direct — everything else is standard plumbing. Tell me your answers to §9 and I'll turn this into a concrete implementation + test plan (and, per our usual rule, I won't build anything until you say go).
