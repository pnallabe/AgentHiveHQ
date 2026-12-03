"""Tests for the AI sales agents MVP (reply handling, approvals, decks, guardrails).

LLM is never called: ``llm.complete`` is patched to return ``None`` (template
fallback) or a canned string.  Unique emails per test keep them order-independent.
"""
from __future__ import annotations

import io
import uuid

import pytest
from sqlalchemy import select

from app.core.config import settings
from app.modules.agents import llm
from app.modules.agents.classifier import classify_reply
from app.modules.agents.guardrails import check_claims
from app.shared.db_models import OutreachProspect, OutreachSuppression

ADMIN = {"X-Outreach-Admin-Key": "test-admin-key"}


@pytest.fixture(autouse=True)
def _configure(monkeypatch):
    monkeypatch.setattr(settings, "OUTREACH_ADMIN_KEY", "test-admin-key")
    monkeypatch.setattr(settings, "SECRET_KEY", "test-secret")

    async def _no_llm(*_a, **_k):
        return None

    monkeypatch.setattr(llm, "complete", _no_llm)


async def _prospect(client) -> tuple[str, str]:
    tag = uuid.uuid4().hex[:8]
    email = f"cro-{tag}@lender-{tag}.example"
    csv_bytes = (
        "company,email,contact_name,title,segment,aum_band\n"
        f"Lender {tag},{email},Jane Doe,CRO,fintech-lender,100m-500m\n"
    ).encode()
    res = await client.post(
        "/api/v1/outreach/admin/prospects/import",
        files={"file": ("p.csv", io.BytesIO(csv_bytes), "text/csv")}, headers=ADMIN,
    )
    assert res.json()["created"] == 1
    res = await client.get("/api/v1/outreach/admin/prospects", headers=ADMIN)
    pid = next(p["id"] for p in res.json() if p["email"] == email)
    return pid, email


@pytest.mark.parametrize("text,label", [
    ("Please remove me from your list", "unsubscribe"),
    ("I am out of office until Monday", "out_of_office"),
    ("Not interested, thanks", "not_interested"),
    ("Sounds good, let's chat next week", "interested"),
    ("Budget is tight this quarter", "objection"),
    ("Who is this?", "unknown"),
    ("Interested, but please unsubscribe my colleague", "unsubscribe"),
])
def test_classify_reply(text, label):
    assert classify_reply(text) == label


def test_guardrails_flag_risky_claims():
    assert check_claims("We are SOC 2 certified and guarantee approval") != []
    assert "unverified numeric claim: 40%" in check_claims("Cuts costs by 40%")
    assert check_claims("Generate an SR 11-7 audit package in 5 minutes, not 6 weeks.") == []


@pytest.mark.asyncio
async def test_agents_require_admin_key(client):
    res = await client.get("/api/v1/agents/admin/actions")
    assert res.status_code == 401


@pytest.mark.asyncio
async def test_interested_reply_queues_booking_draft_and_approval(client):
    pid, _ = await _prospect(client)
    res = await client.post(
        "/api/v1/agents/admin/replies",
        json={"prospect_id": pid, "text": "Sounds good, happy to chat"}, headers=ADMIN,
    )
    assert res.status_code == 200
    action = res.json()
    assert action["action_type"] == "reply_interested"
    assert action["status"] == "pending_approval"
    assert len(action["output_payload"]["slots"]) == 3
    assert "Hi Jane" in action["output_payload"]["draft"]

    ok = await client.post(
        f"/api/v1/agents/admin/actions/{action['id']}/approve",
        json={"decided_by": "founder"}, headers=ADMIN,
    )
    assert ok.status_code == 200 and ok.json()["status"] == "approved"
    # A decision is final.
    again = await client.post(
        f"/api/v1/agents/admin/actions/{action['id']}/reject",
        json={"decided_by": "founder"}, headers=ADMIN,
    )
    assert again.status_code == 409


@pytest.mark.asyncio
async def test_unsubscribe_reply_suppresses_immediately(client, db_session):
    pid, email = await _prospect(client)
    res = await client.post(
        "/api/v1/agents/admin/replies",
        json={"prospect_id": pid, "text": "Stop emailing me"}, headers=ADMIN,
    )
    assert res.json()["status"] == "auto"
    assert res.json()["output_payload"]["effect"] == "suppressed"

    sup = (await db_session.execute(
        select(OutreachSuppression).where(OutreachSuppression.email == email)
    )).scalars().first()
    prospect = await db_session.get(OutreachProspect, pid)
    await db_session.refresh(prospect)
    assert sup is not None
    assert prospect.status == "unsubscribed"


@pytest.mark.asyncio
async def test_objection_with_unsafe_llm_draft_is_blocked(client, monkeypatch):
    async def _unsafe(*_a, **_k):
        return "We are SOC 2 certified and guarantee 40% savings.", "test-model"

    monkeypatch.setattr(llm, "complete", _unsafe)
    pid, _ = await _prospect(client)
    res = await client.post(
        "/api/v1/agents/admin/replies",
        json={"prospect_id": pid, "text": "What about pricing?"}, headers=ADMIN,
    )
    body = res.json()
    assert body["status"] == "blocked"
    assert body["guardrail_flags"]
    assert body["model"] == "test-model"


@pytest.mark.asyncio
async def test_generate_deck_returns_pptx_and_logs_action(client):
    pid, _ = await _prospect(client)
    res = await client.post(f"/api/v1/agents/admin/decks/{pid}", headers=ADMIN)
    assert res.status_code == 200
    assert res.content[:2] == b"PK"  # PPTX is a zip container

    from pptx import Presentation
    prs = Presentation(io.BytesIO(res.content))
    assert len(prs.slides) == 5

    log = await client.get("/api/v1/agents/admin/actions?agent=deck", headers=ADMIN)
    assert any(a["prospect_id"] == pid for a in log.json())


@pytest.mark.asyncio
async def test_unknown_prospect_returns_404(client):
    res = await client.post(
        "/api/v1/agents/admin/replies",
        json={"prospect_id": "nope", "text": "hi"}, headers=ADMIN,
    )
    assert res.status_code == 404


async def _approve_interested(client, pid):
    res = await client.post(
        "/api/v1/agents/admin/replies",
        json={"prospect_id": pid, "text": "Sounds good, let's chat"}, headers=ADMIN,
    )
    aid = res.json()["id"]
    await client.post(
        f"/api/v1/agents/admin/actions/{aid}/approve",
        json={"decided_by": "founder"}, headers=ADMIN,
    )
    log = await client.get("/api/v1/agents/admin/actions?limit=500", headers=ADMIN)
    return next(
        a for a in log.json()
        if a["action_type"] == "send_draft" and a["input_payload"]["source_action_id"] == aid
    )


@pytest.mark.asyncio
async def test_approve_is_dry_run_when_sending_disabled(client, monkeypatch):
    monkeypatch.setattr(settings, "OUTREACH_SEND_ENABLED", False)
    sent = []

    async def _fake_send(**kw):
        sent.append(kw)

    monkeypatch.setattr("app.modules.agents.orchestrator.send_outreach_email", _fake_send)
    pid, _ = await _prospect(client)
    action = await _approve_interested(client, pid)
    assert action["output_payload"]["dry_run"] is True
    assert sent == []


@pytest.mark.asyncio
async def test_approve_sends_with_unsubscribe_footer_when_enabled(client, monkeypatch):
    monkeypatch.setattr(settings, "OUTREACH_SEND_ENABLED", True)
    monkeypatch.setattr(settings, "OUTREACH_POSTAL_ADDRESS", "1 Main St, Austin TX")
    sent = []

    async def _fake_send(**kw):
        sent.append(kw)
        return None

    monkeypatch.setattr("app.modules.agents.orchestrator.send_outreach_email", _fake_send)
    pid, email = await _prospect(client)
    action = await _approve_interested(client, pid)
    assert action["output_payload"]["sent"] is True
    assert sent[0]["to_email"] == email
    assert "1 Main St" in sent[0]["body"] and "/outreach/u/" in sent[0]["body"]


@pytest.mark.asyncio
async def test_approve_does_not_send_to_suppressed_address(client, db_session, monkeypatch):
    monkeypatch.setattr(settings, "OUTREACH_SEND_ENABLED", True)
    monkeypatch.setattr(settings, "OUTREACH_POSTAL_ADDRESS", "1 Main St, Austin TX")
    sent = []

    async def _fake_send(**kw):
        sent.append(kw)

    monkeypatch.setattr("app.modules.agents.orchestrator.send_outreach_email", _fake_send)
    pid, email = await _prospect(client)
    res = await client.post(
        "/api/v1/agents/admin/replies",
        json={"prospect_id": pid, "text": "Sounds good, let's chat"}, headers=ADMIN,
    )
    db_session.add(OutreachSuppression(email=email, reason="manual"))
    await db_session.commit()
    await client.post(
        f"/api/v1/agents/admin/actions/{res.json()['id']}/approve",
        json={"decided_by": "founder"}, headers=ADMIN,
    )
    assert sent == []
