"""Regression tests for the launch-readiness P0 fixes.

Covers: route-level auth coverage, production config guards, open-redirect
protection, public-endpoint abuse controls, cross-tenant aggregate isolation,
and SHAP-derived adverse-action reason codes.
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

import pytest
from fastapi.routing import APIRoute
from httpx import AsyncClient

from app.core import dependencies as deps
from app.core.config import Settings, settings
from app.main import app
from app.modules.governance.service import GovernanceDashboardService
from app.modules.underwriting import service as uw_service
from app.shared.db_models import DecisionRecord, Tenant


# ── 1. Every route is authenticated unless explicitly allow-listed as public ──

_AUTH_DEPENDENCIES = {
    "require_firebase_user",
    "get_firebase_token",
    "require_executive_role",
    "require_tenant",
    "require_tenant_role",
    "require_tenant_or_api_key",
    "require_outreach_admin",
    "_auth_dep",
}

# Intentionally public surface. Anything not listed here MUST carry an auth dep.
_PUBLIC_ROUTES = {
    ("GET", "/api/health"),
    ("POST", "/api/underwriting/decision/demo"),
    ("POST", "/api/v1/tenant-inquiries"),
    ("POST", "/api/v1/sample-audit-package"),
    # Outreach links embedded in outbound email (signed token / opaque id).
    ("GET", "/api/v1/outreach/u/{token}"),
    ("POST", "/api/v1/outreach/u/{token}"),
    ("GET", "/api/v1/outreach/t/{message_id}.gif"),
    ("GET", "/api/v1/outreach/c/{message_id}"),
    # SSO bootstrap (pre-login by nature). NOTE: scim/webhook signature verification
    # is still TODO (tracked as P1 in docs/LAUNCH_READINESS_AUDIT.md); the handler is
    # inert (logs only) and returns 503 unless WorkOS is configured.
    ("GET", "/api/v1/sso/status"),
    ("GET", "/api/v1/sso/authorize"),
    ("GET", "/api/v1/sso/callback"),
    ("POST", "/api/v1/sso/scim/webhook"),
}


def _dependency_names(dependant) -> set[str]:
    names: set[str] = set()
    for sub in dependant.dependencies:
        if sub.call is not None:
            names.add(getattr(sub.call, "__name__", ""))
        names |= _dependency_names(sub)
    return names


def test_all_non_public_routes_require_auth():
    unprotected = []
    for route in app.routes:
        if not isinstance(route, APIRoute):
            continue
        names = _dependency_names(route.dependant)
        for method in route.methods - {"HEAD", "OPTIONS"}:
            if (method, route.path) in _PUBLIC_ROUTES:
                continue
            if not (names & _AUTH_DEPENDENCIES):
                unprotected.append(f"{method} {route.path}")
    assert not unprotected, "Unauthenticated routes:\n" + "\n".join(sorted(unprotected))


@pytest.mark.asyncio
async def test_integration_register_requires_executive(client: AsyncClient, monkeypatch):
    """With auth enforced, anonymous callers cannot register/deregister integrations."""
    monkeypatch.setattr(deps, "_SKIP_AUTH", False)
    r = await client.post("/api/integrations", json={"manifest": {}})
    assert r.status_code in (401, 403)
    r = await client.delete("/api/integrations/anything")
    assert r.status_code in (401, 403)


@pytest.mark.asyncio
@pytest.mark.parametrize("path", [
    "/api/analytics/cc-valuation/assumptions",
    "/api/analytics/mrm/models",
    "/api/analytics/compliance/health-score",
])
async def test_formerly_open_analytics_routes_reject_anonymous(client: AsyncClient, monkeypatch, path):
    monkeypatch.setattr(deps, "_SKIP_AUTH", False)
    r = await client.get(path)
    assert r.status_code in (401, 403), f"{path} -> {r.status_code}"


# ── 2. Production configuration guards ───────────────────────────────────────

def test_production_refuses_default_secret(monkeypatch):
    monkeypatch.setenv("ANALYTICS_SKIP_AUTH", "false")
    with pytest.raises(ValueError, match="SECRET_KEY"):
        Settings(APP_ENV="production", DATABASE_URL="postgresql+asyncpg://u:p@h/db")


def test_production_refuses_auth_bypass(monkeypatch):
    monkeypatch.setenv("ANALYTICS_SKIP_AUTH", "true")
    with pytest.raises(ValueError, match="ANALYTICS_SKIP_AUTH"):
        Settings(
            APP_ENV="production", SECRET_KEY="x" * 40,
            DATABASE_URL="postgresql+asyncpg://u:p@h/db",
        )


def test_production_accepts_safe_config(monkeypatch):
    monkeypatch.setenv("ANALYTICS_SKIP_AUTH", "false")
    s = Settings(
        APP_ENV="production", SECRET_KEY="x" * 40,
        DATABASE_URL="postgresql+asyncpg://u:p@h/db",
    )
    assert s.APP_ENV == "production"


def test_model_loader_fails_closed_in_production(monkeypatch, tmp_path):
    from app.modules.underwriting import model as model_mod

    monkeypatch.setattr(settings, "APP_ENV", "production")
    with pytest.raises(RuntimeError):
        model_mod.load_or_mock(str(tmp_path / "missing.pkl"))


# ── 3. Outreach: open redirect & CAN-SPAM guard ──────────────────────────────

@pytest.mark.asyncio
@pytest.mark.parametrize("target", [
    "https://evil.example.com/phish",
    "http://agenthivehq.com/insecure-scheme",
    "javascript:alert(1)",
    "https://agenthivehq.com.evil.example.com/",
])
async def test_click_tracker_rejects_foreign_redirects(client: AsyncClient, target):
    r = await client.get(f"/api/v1/outreach/c/{uuid.uuid4()}", params={"to": target},
                         follow_redirects=False)
    assert r.status_code == 400


@pytest.mark.asyncio
async def test_click_tracker_allows_own_domain(client: AsyncClient):
    r = await client.get(f"/api/v1/outreach/c/{uuid.uuid4()}",
                         params={"to": "https://agenthivehq.com/signup"},
                         follow_redirects=False)
    assert r.status_code == 302


@pytest.mark.asyncio
async def test_sequencer_refuses_live_send_without_postal_address(db_session, monkeypatch):
    from app.modules.outreach.sequencer import run_sequencer

    monkeypatch.setattr(settings, "OUTREACH_SEND_ENABLED", True)
    monkeypatch.setattr(settings, "OUTREACH_POSTAL_ADDRESS", "")
    result = await run_sequencer(db_session)
    assert result["dry_run"] is True


# ── 4. Public endpoint abuse controls ────────────────────────────────────────

@pytest.mark.asyncio
async def test_sample_package_emails_each_address_once_per_day(client: AsyncClient, monkeypatch):
    sent: list[str] = []

    async def _fake_send(*, name, email, company):
        sent.append(email)
        return True

    from app.modules.inquiries import api as inquiries_api
    monkeypatch.setattr(inquiries_api, "send_sample_package", _fake_send)

    async def _noop(_inquiry):
        return None
    monkeypatch.setattr(inquiries_api, "notify_new_inquiry", _noop)

    email = f"victim-{uuid.uuid4().hex[:8]}@example.com"
    body = {"name": "Eve", "email": email, "company": "Acme Lending"}
    for _ in range(3):
        r = await client.post("/api/v1/sample-audit-package", json=body)
        assert r.status_code == 201
    assert sent == [email]


@pytest.mark.asyncio
async def test_demo_endpoint_is_rate_limited(client: AsyncClient):
    payload = {
        "income": 60000, "employment_length": 3, "housing_status": "rent",
        "credit_score": 700, "scenario_tag": "prime_applicant",
    }
    statuses = [
        (await client.post("/api/underwriting/decision/demo", json=payload)).status_code
        for _ in range(65)
    ]
    assert 429 in statuses
    assert statuses[0] == 200


# ── 5. Governance aggregates never mix tenants ───────────────────────────────

async def _mk_tenant(db, slug: str) -> Tenant:
    t = Tenant(slug=slug, display_name=slug)
    db.add(t)
    await db.flush()
    return t


def _decision(tenant_id: str, limit: float) -> DecisionRecord:
    return DecisionRecord(
        input_payload={"income": 80000}, decision="approve", credit_limit=limit,
        apr=15.0, confidence_score=0.9, risk_segment="prime", reason_codes=[],
        shap_values={}, model_version="t", rules_triggered=[], demo_mode=False,
        tenant_id=tenant_id, created_at=datetime.now(tz=timezone.utc),
    )


@pytest.mark.asyncio
async def test_dashboard_averages_are_tenant_scoped(db_session):
    tag = uuid.uuid4().hex[:8]
    a = await _mk_tenant(db_session, f"a-{tag}")
    b = await _mk_tenant(db_session, f"b-{tag}")
    db_session.add_all([_decision(a.id, 1000.0), _decision(a.id, 3000.0), _decision(b.id, 50000.0)])
    await db_session.flush()

    svc = GovernanceDashboardService()
    out_a = await svc.get(db_session, period="all_time", tenant_id=a.id)
    out_b = await svc.get(db_session, period="all_time", tenant_id=b.id)
    assert out_a["average_credit_limit"] == 2000.0
    assert out_b["average_credit_limit"] == 50000.0
    assert out_a["average_apr"] == 15.0


@pytest.mark.asyncio
async def test_bias_report_flags_insufficient_data(db_session):
    tag = uuid.uuid4().hex[:8]
    t = await _mk_tenant(db_session, f"bias-{tag}")
    db_session.add(_decision(t.id, 1000.0))
    await db_session.flush()
    out = await GovernanceDashboardService().bias_report(db_session, tenant_id=t.id)
    assert out["sufficient_data"] is False
    assert out["analysis_note"]


# ── 6. Adverse-action reasons come from SHAP, not a constant ─────────────────

def test_reason_codes_follow_most_negative_shap_factors():
    shap = {
        "credit_score_imputed": -0.90,
        "income_log": -0.40,
        "income_band": -0.10,   # same reason as income_log -> deduplicated
        "employment_length": 0.20,
        "housing_encoded": -0.05,
        "thin_file_flag": 0.0,
    }
    codes = uw_service._reason_codes_from_shap(shap)
    assert [c.code for c in codes] == ["CREDIT_SCORE_FACTOR", "INCOME_FACTOR", "HOUSING_STATUS_FACTOR"]
    assert len(codes) <= 4


def test_reason_codes_fallback_when_no_negative_factor():
    codes = uw_service._reason_codes_from_shap({"income_log": 0.3})
    assert [c.code for c in codes] == ["HIGH_RISK_PROFILE"]
