# AgentHive Customer Demo Video Playbook (Gamma + Live Product + Loom)

**Target Persona:** Head of Model Risk / Chief Risk Officer (CRO) at mid-market fintech & specialty lenders ($100M–$5B AUM)  
**Format:** 4-Minute Flagship Product Demo (Gamma-style PPT → Live Product Walkthrough → Sample Audit Package CTA)  
**Environment:** Local dev server (`http://localhost:9002`) + Loom Desktop App

---

## Part 1: End-to-End Production Workflow

```
1. PREP & SEED (5 min)
   ├─ Start local backend (port 8000) & frontend (port 9002)
   ├─ Open 4 browser tabs in a clean Chrome profile (no bookmarks bar, 100% zoom):
   │    Tab 1: Gamma.app Presentation (or http://localhost:9002/user-deck)
   │    Tab 2: http://localhost:9002/lab/underwriting
   │    Tab 3: http://localhost:9002/lab/governance
   │    Tab 4: http://localhost:9002/audit-package
   └─ Run 3–5 live/batch decisions in /lab/underwriting so /lab/governance has fresh telemetry

2. GENERATE GAMMA DECK (5 min)
   ├─ Open Gamma.app → "Create new" → "Paste in text" → "Generate"
   ├─ Paste the exact Gamma Prompt & Card Outline from Part 2 below
   ├─ Select Dark Slate / FinTech Blue theme (16:9 widescreen, minimal text per card)
   └─ Switch Gamma to Present Mode on Tab 1

3. CONFIGURE LOOM (2 min)
   ├─ Mode: "Screen + Camera" (bottom-left circle bubble, 1080p, Do Not Disturb ON)
   ├─ Audio: External mic / AirPods checked via Loom's audio meter
   └─ Record in one continuous 4-minute take (or pause between Tab 1 → Tab 2)

4. POST-RECORDING & DISTRIBUTION (3 min)
   ├─ Trim 2-sec dead air at start/end in Loom
   ├─ Title: "AgentHive: Pass Your Next SR 26-2 / SR 11-7 Model-Risk Exam in Weeks (4-Min Demo)"
   ├─ Add Loom CTA Button: "Download Sample Audit Package" → https://agenthivehq.com/audit-package
   └─ Enable transcript & chapters; embed in CRO outbound emails & /audit-package page
```

### Local Pre-Flight Commands
Run these in two terminals before hitting Record in Loom:
```bash
# Terminal 1 — Backend (FastAPI on :8000)
./start_agenthive_backend.sh

# Terminal 2 — Frontend (Next.js on :9002)
./start_agenthive_frontend.sh
```

---

## Part 2: Copy-Paste Gamma.app Prompt & Slide Outline

Paste the block below directly into **Gamma.app → Generate → Paste in text** (choose *8 cards*, *Condensed text*, *Dark Navy/Slate theme*):

```markdown
Create an 8-slide executive B2B fintech presentation for Chief Risk Officers and Heads of Model Risk at mid-market lenders ($100M–$5B AUM). Tone: authoritative, regulatory-grade, concise. Visual style: dark slate background (#05050A), electric blue (#3366F4) and emerald accents, crisp stat callouts, minimal body text.

---
Card 1: Title Slide
Headline: Pass Your Next Model-Risk Exam. In Weeks, Not Years.
Subheadline: AgentHive — Governance-Native Credit Decisioning for Regulated Lenders.
Badges: SR 26-2 & SR 11-7 Ready · ECOA / Reg B Compliant · Customer-Owned Models

---
Card 2: The Three-Way Bind for Mid-Market Lenders
1. Thin-File Gap: 45M Americans are credit-invisible; FICO leaves 10–25% incremental approvals on the table.
2. Governance Gap: SR 26-2 / SR 11-7 model validation takes 9–18 months and ~800 hours/year of manual MRM assembly. ~40% of OCC model-governance exams fail.
3. Black-Box Vendor Trap: Model-as-a-service vendors (Upstart, Zest) keep the model while you bear the credit risk and regulatory liability.

---
Card 3: The Regulatory Reality in 2026
- SR 26-2 (April 2026) superseded SR 11-7, scaling expectations to model materiality.
- CFPB & State AGs enforce ECOA / Reg B: "The algorithm is too complex" is never an excuse for missing adverse-action codes.
- Sponsor banks demand cryptographic audit receipts, not slide decks.

---
Card 4: Meet AgentHive — Two Tightly Coupled Layers
- RuleSense Underwriting Engine: Monotonic cash-flow + thin-file ML scoring (HistGradientBoosting, AUC 0.836) with real-time SHAP + FCRA §615 reason codes.
- Audit Fabric (The Wedge): Write-time SHA-256 hash-chained decision logs, four-fifths + BISG fair-lending monitoring, human-override audit trail, and One-Click Exam Packages.
- You own the model, the weights, and the audit trail.

---
Card 5: How It Works (Architecture)
MeridianLink / REST API → RuleSense Policy Rules + Monotonic ML → SHAP TreeExplainer + FCRA §615 Codes → SHA-256 Hash-Chained DB + HMAC Webhooks → One-Click SR 26-2 Exam Package.

---
Card 6: Live Product Walkthrough (Transition Slide)
Headline: See a Decision the Way Your Examiner Will.
Subheadline: Switching to live AgentHive: Thin-File Underwriting → Governance Dashboard → One-Click Exam Package.

---
Card 7: Why Lenders Deploy AgentHive in 6–10 Weeks
- MeridianLink-ready REST adapter + HMAC-signed webhooks (`decision.created`, `decision.review`, `bias.alert`).
- PII-redacted persistence (`input_payload_hash` + `prev_hash -> record_hash`).
- AI Copilot provides plain-English narratives strictly outside the decision path (SR 26-2 GenAI-safe).

---
Card 8: Call to Action
Headline: Don't Walk Into Your Next Exam With Spreadsheets.
Primary CTA: Get a Sample Audit Package (generated by the exact same code path as production).
URL: agenthivehq.com/audit-package
```

---

## Part 3: 4-Minute Flagship Demo Script (Gamma + Live Product + Loom)

> **Pacing tip:** Speak at ~135 words/minute. Smile on the camera bubble during the opening 15 seconds, keep cursor movements slow and deliberate, and pause 1 full second after clicking each major button.

### Scene 1 — Hook & The Problem (0:00 – 1:05) · *Tab 1: Gamma Cards 1–5*
* **0:00 – 0:20 (Card 1):**
  > *"If you're a Chief Risk Officer or Head of Model Risk at a mid-market lender, you're stuck in a frustrating bind: your lending team wants to approve more thin-file borrowers with ML, but your sponsor bank and examiners are asking for SR 26-2 and SR 11-7 validation packages that take 9 months and 800 hours of manual work to assemble."*
* **0:20 – 0:45 (Cards 2–3 — click through smoothly):**
  > *"And if you use a black-box underwriting vendor, you still carry the credit risk and ECOA liability—even though you can't inspect their weights or prove effective challenge. In 2026, 'the algorithm is too complex' doesn't fly with the CFPB or state AGs."*
* **0:45 – 1:05 (Cards 4–6):**
  > *"That's why we built AgentHive: governance-native credit decisioning where you own the model, and the SR 26-2 audit package is generated on demand from live data. Let me show you a decision the way your examiner will see it."*

---

### Scene 2 — Live Underwriting & "AI Receipt" (1:05 – 2:10) · *Tab 2: `/lab/underwriting`*
* **Action:** Switch to Tab 2 (`http://localhost:9002/lab/underwriting`).
* **1:05 – 1:25:**
  > *"Here in RuleSense, I'm submitting a thin-file applicant—no bureau score, $75,000 income, 3 years employment, plus cash-flow signals like income stability and zero 90-day NSF events."*
* **Action:** Select/fill a thin-file or near-prime scenario and click **Run Decision**. Point cursor at the response panel.
* **1:25 – 1:50:**
  > *"In under 200 milliseconds, our monotonic HistGradientBoosting model returns the decision, credit limit, and APR. More importantly, look at the right side: every feature contribution is computed in real time with SHAP TreeExplainer, and declines automatically map to up to four FCRA Section 615 / Reg B adverse-action reason codes."*
* **1:50 – 2:10:**
  > *"And under the hood, we don't just log a JSON blob. AgentHive strips PII, hashes the raw input payload, and chains every DecisionRecord to the previous record with a write-time SHA-256 hash—giving your examiners a cryptographic receipt for every millisecond."*

---

### Scene 3 — Governance Dashboard, Fair Lending & One-Click Exam Package (2:10 – 3:25) · *Tab 3: `/lab/governance`*
* **Action:** Switch to Tab 3 (`http://localhost:9002/lab/governance`).
* **2:10 – 2:35:**
  > *"Now let's switch to the examiner-facing Governance Dashboard. At the top, you see your live SR 26-2 / SR 11-7 Exam-Readiness Score—tracking hash-chain integrity, adverse-action coverage, four-fifths parity, and live telemetry—with demo-mode records strictly excluded."*
* **Action:** Scroll briefly over the Segment Approval chart, then click the **Bias Report** tab.
* **2:35 – 2:55:**
  > *"In the Bias Report tab, AgentHive continuously runs the four-fifths disparate-impact test across income bands—and supports optional zero-PII BISG demographic proxy monitoring—automatically flagging and firing an HMAC `bias.alert` webhook if any ratio drops below 0.80."*
* **Action:** Click back to **Overview** and click the blue **One-Click Exam Package** button in the top-right toolbar.
* **2:55 – 3:25:**
  > *"And here is the wedge that saves MRM teams 800 hours a year: clicking **One-Click Exam Package** pulls live model inventory, validation metrics, fair-lending results, and the hash-chained audit trail into a self-contained SR 26-2 Model Validation Report in seconds—ready for your validator, sponsor bank, or OCC examiner."*

---

### Scene 4 — Architecture & Call to Action (3:25 – 4:00) · *Tab 4: `/audit-package`*
* **Action:** Switch to Tab 4 (`http://localhost:9002/audit-package`).
* **3:25 – 3:45:**
  > *"You don't have to rip out your LOS to get this—we have a MeridianLink-ready REST adapter and HMAC webhooks that deploy alongside your stack in weeks."*
* **Action:** Highlight the gated form on `/audit-package`.
* **3:45 – 4:00:**
  > *"If you want to inspect the exact Model Validation Report our system generates before we even get on a call, drop your work email at `agenthivehq.com/audit-package`—or click the button below this Loom—and we'll send a live sample package straight to your inbox. Thanks for watching."*

---

## Part 4: Loom Quality Checklist (Before Sharing)
- [ ] **Length:** 3:30 – 4:15 (under 4.5 min maximizes CRO completion rate).
- [ ] **No dead air / "umms":** Use Loom's *Trim* tool on the intro/outro.
- [ ] **PII check:** Ensure no real customer names or personal emails appear in any tab.
- [ ] **Loom CTA Button:** Link directly to `/audit-package` (not a generic calendar link).
