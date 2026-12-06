# AgentHiveHQ - Launch Readiness Audit

Scope: `docs/PRD.md` and supporting docs versus the code in `backend/` and `src/` (Next.js).
Method: each feature was traced UI -> API -> persisted result. A feature was not counted as working because its UI exists.
Test baseline after fixes: backend `pytest` 106 passed (21 new launch tests); frontend `tsc --noEmit` clean.

## 1. Verdict

**Not ready for paying regulated customers. Ready for a gated design-partner / demo launch after the actions in section 5.**

The P0 security and honesty defects found during the audit are fixed and covered by tests. What remains are product-truth gaps:
the bundled model is trained on synthetic data, the DB-level audit chain is not persisted, and there is no billing, monitoring or SOC 2.

## 2. PRD-derived requirements checklist

Legend: [x] verified working, [~] partial, [ ] not implemented, [!] defective at audit time (now fixed unless noted).

### Underwriting
- [x] `POST /decision` returns approve/decline/refer, PD, limit, APR, and persists a `DecisionRecord`.
- [x] SHAP per-decision attribution (LinearExplainer on logistic regression).
- [x] Adverse-action reason codes derived from SHAP, max 4, deduplicated. [!] Previously returned a generic code.
- [x] Model version label (`sha256:<12>`) persisted and returned with each decision.
- [!] Model must fail closed in production. Previously silently fell back to a mock.
- [ ] PRD says "GBM with monotonic constraints". Actual model is logistic regression. **Conflict.**
- [ ] PRD says "calibrated PD". No calibration step or validation evidence exists. **Unimplemented.**
- [~] Client-supplied `demo_mode` on the live endpoint. Ambiguous: the PRD does not say who may set it.

### Governance / fair lending
- [x] Governance metrics (approval rate, avg limit/APR), tenant scoped. [!] Averages leaked across tenants (cartesian product).
- [x] Four-fifths adverse-impact report. Now reports `sufficient_data` / `analysis_note` instead of a false pass.
- [~] Protected-class analysis. Only proxy groups are available. No real demographic data, so no fair-lending conclusion can be drawn.
- [x] SR 11-7 exam package export with SHA-256 chain digest. [!] Previously made false claims about the model and controls.
- [ ] "Hash-chained immutable audit trail" persisted in the DB. Only an export-time digest exists. Needs an Alembic migration (P0 backlog).

### Copilot
- [~] Explanations are generated, but not grounded to a persisted `decision_id`.

### Analytics (executive)
- [x] cc-valuation, cc-portfolio, mrm, compliance, dns routes. [!] Were unauthenticated. Now `require_executive_role`.
- [!] Frontend pages called localhost / wrong path / sent no token. Fixed with `authFetch`.

### Tenancy, auth, integrations
- [x] Firebase auth, tenant membership verified in the DB, API keys.
- [!] Integration register/deregister were open. Now executive only.
- [~] WorkOS SSO and SCIM. SCIM request signature verification and the SSO callback were not verified end to end.
- [ ] Tenant self-serve provisioning (manual today).
- [ ] Billing / metering (pricing page exists, no backend).

### Outreach / go-to-market
- [x] Sequencer, templates, unsubscribe, click tracking.
- [!] Open redirect on `/c/{id}`; unauthenticated mail-bombing via `/sample-audit-package`; no CAN-SPAM postal address. All fixed.
- [ ] Prospect enrichment, SPF/DKIM/DMARC verification, and the `OUTREACH_SEND_ENABLED` flip.

### Platform / non-functional
- [x] Cloud Run deploy via Cloud Build. [!] No production config guards, no CI, no `.dockerignore`, TS errors ignored. Fixed.
- [ ] Monitoring / alerting / SLOs. [ ] SOC 2. [ ] Site-wide CSP (other security headers added).

### Ambiguities and conflicts to resolve in the PRD
1. Model class: PRD "GBM, monotonic" versus code logistic regression.
2. "Calibrated PD" has no acceptance criterion.
3. "Immutable audit trail" is undefined: DB-enforced, or export-time digest?
4. Appendix A states all items are consistent; the audit found conflicts, so it should be removed or regenerated.
5. SOC 2 "ready" / "aligned" is used as a claim across the site; there is no program behind it.
6. Uptime SLA percentages are advertised with no measurement.

## 3. Gap analysis

| # | Requirement / feature | Expected behavior | Current implementation | Audit result | Issue | Business impact | Corrective action | Priority | Dependencies |
|---|---|---|---|---|---|---|---|---|---|
| 1 | Route authorization | Privileged routes need an executive role | Fixed: dns, mrm, compliance, cc-*, integrations gated; structural route-audit test | Complete (was Defective) | Open privileged routes | Data exposure | Done | P0 | - |
| 2 | Tenant isolation in governance | Metrics only from the caller's tenant | Fixed: aggregate over `DecisionRecord` with tenant scope | Complete (was Defective) | Cross-tenant leak | Confidentiality breach | Done | P0 | - |
| 3 | Production config safety | Refuse to boot with default secrets/SQLite/auth bypass | `enforce_production_safety` validator | Complete | Unsafe defaults | Account takeover | Done. **Verify prod secrets satisfy the guard before deploy** | P0 | Secret Manager |
| 4 | Model in production | Fail closed if the trained artifact is missing | `load_or_mock` raises in production | Complete | Silent mock | Wrong decisions | Done | P0 | - |
| 5 | Adverse-action reasons | SHAP-driven, max 4 | `_reason_codes_from_shap` | Complete | Generic code | ECOA/FCRA exposure | Done | P0 | - |
| 6 | Exam package honesty | Claims match reality | Honest model/data text, limitations, chain digest | Complete | False control claims | Regulatory misrepresentation | Done | P0 | - |
| 7 | Abuse controls | Rate-limit public endpoints | Per-process sliding window (inquiries, sample audit, demo, explain) | Partially Complete | Per-process only; not shared across Cloud Run instances | Abuse still possible at scale | Move to Redis / Cloud Armor | P1 | Infra |
| 8 | Outreach safety | No open redirect; CAN-SPAM compliant | Allowlist redirect; postal address required for live send | Complete | Open redirect, missing address | Legal / deliverability | Done. **Set `OUTREACH_POSTAL_ADDRESS`** | P0 | Business address |
| 9 | Frontend -> backend wiring | Analytics pages call the right API with a token | `authFetch`, `NEXT_PUBLIC_API_URL` | Complete | Wrong base and no token | Broken executive pages | Done. **Set `NEXT_PUBLIC_API_URL` at build** | P0 | Cloud Build sub |
| 10 | Post-login routing | Login lands in the in-app tenant portal | `safeNextPath` + `/tenant-portal`; navbar in-app | Complete | Redirected to `localhost:3005` CRP | Login dead-ends in prod | Done. `src/lib/crp-routing.ts` is now dead code: delete | P0 | - |
| 11 | Marketing truthfulness | No unmeasured volume/uptime/SOC 2 claims | Claims removed from login, signup, pricing, trust strip, hero ticker, about, footer | Complete | Fabricated stats | FTC / reputational | Done. Investor deck still has roadmap milestones (labelled) | P0 | - |
| 12 | Placeholder dashboard | No fake data | `/dashboard` redirects to tenant portal | Complete | Random numbers | Credibility | Done | P1 | - |
| 13 | CI and build hygiene | Tests and typecheck gate merges | `.github/workflows/ci.yml`, `.dockerignore`, TS errors enforced | Complete | None existed | Regressions ship | Done. ESLint is not installed: add | P1 | - |
| 14 | Security headers | HSTS, nosniff, frame deny, CSP | All except CSP | Partially Complete | No CSP | XSS blast radius | Add a nonce-based CSP | P2 | Firebase/WorkOS origins |
| 15 | Credit model validity | Trained on real or validated data, calibrated, monotonic | Synthetic-trained logistic regression | Defective (product) | Not a defensible credit model | Cannot be used for real lending | Train/validate on design-partner data; calibration; MRM validation | **P0 for real customers** | Data partner |
| 16 | Persisted audit hash chain | Tamper-evident in DB | Export-time digest only | Partially Complete | Not persisted | Weak audit claim | Alembic migration adding `prev_hash`/`hash` | P0 backlog | Alembic |
| 17 | Copilot grounding | Explains a specific persisted decision | Free-form inputs | Partially Complete | Can explain non-existent decisions | Misleading explanations | Require `decision_id`, load from DB | P1 | - |
| 18 | `demo_mode` on live endpoint | Server decides | Client-supplied | Partially Complete | Client can influence behavior | Audit ambiguity | Restrict to demo tenants/keys | P1 | - |
| 19 | SSO / SCIM | Verified signatures, working callback | Not verified end to end | Partially Complete | Possible spoofed provisioning | Enterprise blocker | Verify SCIM signature, E2E test with WorkOS | P1 | WorkOS |
| 20 | DB migrations | Alembic is the source of truth | Prod uses `create_all`; drift | Partially Complete | Drift risk | Failed deploys | Baseline and enforce migrations | P1 | - |
| 21 | Billing / metering | Plans enforced | None | Not Implemented | No revenue path | Cannot charge | Stripe + usage metering, or manual invoicing for design partners | P1 (P0 for GA) | - |
| 22 | Monitoring and alerting | SLOs, error alerts, uptime checks | None | Not Implemented | Blind in prod | Undetected outages | Cloud Monitoring, uptime checks, alert policies | P1 | - |
| 23 | Protected-class fair lending | Real disparate-impact testing | Proxy groups only | Partially Complete | Cannot conclude compliance | Regulatory | BISG or partner-supplied demographics; legal review | P1 | Legal |
| 24 | SOC 2 | Report | Not started | Not Implemented | Enterprise blocker | Longer sales cycles | Engage a vendor (Vanta/Drata) | P2 | - |
| 25 | Tenant self-serve provisioning | Signup -> tenant | Manual | Not Implemented | Operational toil | Slows onboarding | Admin tooling; automate later | P2 | - |
| 26 | Prod deps hygiene | Test libs not in the prod image | `pytest`/`faker` in `requirements.txt` | Partially Complete | Larger image/attack surface | Minor | Split `requirements-dev.txt` | P3 | CI update |
| 27 | Outreach deliverability | SPF/DKIM/DMARC, enrichment | Unverified; send disabled | Partially Complete | Mail lands in spam | GTM failure | Verify DNS records, warm up, flip the flag | P1 | Domain DNS |

## 4. Fixes shipped in this pass

Backend: production safety guards; docs/openapi disabled in prod; executive-role gating on privileged routers; tenant-leak fix;
SHAP reason codes; fail-closed model; exam-package honesty plus chain digest; rate limiting; outreach redirect allowlist,
constant-time admin key, HTML escaping, CAN-SPAM postal address; hermetic test config; `.dockerignore`; CI.

Frontend: `authFetch`; analytics pages fixed; security headers; type errors enforced; login/navbar routed in-app; false claims removed; fake dashboard replaced.

Tests: `backend/tests/test_launch_p0.py` (route-auth audit with an explicit public allowlist, production guards, abuse controls,
tenant isolation, reason codes). 18 of its 21 tests fail on the original code.

## 5. Actions only you can take

1. Provide `OUTREACH_POSTAL_ADDRESS` (a real mailing address). Live sends stay dry-run until it is set.
2. Pass `_API_BASE_URL` to the frontend Cloud Build (its default is "placeholder") so `NEXT_PUBLIC_API_URL` is baked in.
3. Check that the prod `SECRET_KEY` and `DATABASE_URL` secrets are not the defaults and that the DB is not SQLite. The backend now refuses to start otherwise.
4. Grant executive-role claims to the users who should see analytics.
5. Decide the model strategy (item 15) and revisit the PRD wording (section 2, conflicts 1 to 6).
6. Delete `src/lib/crp-routing.ts` (unreferenced).
7. Verify SPF/DKIM/DMARC before setting `OUTREACH_SEND_ENABLED=true`.

## 6. Launch sequence

1. **Now (day 0):** do the actions in section 5, deploy backend then frontend, and smoke-test login -> tenant portal -> decision -> exam package.
2. **Design-partner launch (gated):** invite-only tenants, manual provisioning, demo-labelled model, no regulated production decisions.
   Do items 16, 17, 18, 19, 20, 22, 27.
3. **Paid pilot:** items 15, 21, 23, plus a Redis-backed rate limiter and CSP.
4. **GA / enterprise:** SOC 2 (24), self-serve (25), independent model validation.
