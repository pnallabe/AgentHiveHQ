"""Orchestrator: route a prospect reply through classify -> act -> draft -> audit.

Compliance actions (unsubscribe, not-interested) apply immediately and are
logged as ``auto``.  Anything that would contact the prospect is saved as a
``pending_approval`` draft; drafts with guardrail flags are saved ``blocked``.
"""
from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.modules.agents import llm
from app.modules.agents.classifier import classify_reply
from app.modules.agents.guardrails import APPROVED_FACTS, check_claims
from app.modules.agents.scheduling import draft_booking_reply, propose_slots
from app.modules.outreach.mailer import send_outreach_email
from app.modules.outreach.sequencer import is_suppressed, unsubscribe_url_for
from app.shared.db_models import (
    AgentAction,
    OutreachEnrollment,
    OutreachMessage,
    OutreachProspect,
    OutreachSuppression,
)

PROMPT_VERSION = "objection-v1"

_OBJECTION_SYSTEM = (
    "You write short, plain-text replies for a founder at AgentHive (governance-first AI lending). "
    "Under 90 words. Acknowledge the objection, answer only from the approved facts, offer one next step. "
    "Never invent numbers, certifications, customers or guarantees."
)


def _objection_fallback(first_name: str) -> str:
    return (
        f"Hi {first_name},\n\nFair point, thanks for being direct. {APPROVED_FACTS['model_ownership']} "
        f"{APPROVED_FACTS['audit_package']} Happy to send a short walkthrough so you can judge fit "
        "on your own timeline.\n\n" + settings.OUTREACH_FROM_NAME
    )


async def _stop_enrollments(db: AsyncSession, prospect_id: str) -> None:
    rows = (await db.execute(
        select(OutreachEnrollment).where(
            OutreachEnrollment.prospect_id == prospect_id,
            OutreachEnrollment.status == "active",
        )
    )).scalars().all()
    for enr in rows:
        enr.status = "stopped"
        enr.next_send_at = None


async def _mark_replied(db: AsyncSession, prospect_id: str) -> None:
    msg = (await db.execute(
        select(OutreachMessage)
        .where(OutreachMessage.prospect_id == prospect_id, OutreachMessage.replied_at.is_(None))
        .order_by(OutreachMessage.created_at.desc())
    )).scalars().first()
    if msg is not None:
        msg.replied_at = datetime.now(tz=timezone.utc)


async def send_approved_draft(db: AsyncSession, action: AgentAction) -> AgentAction | None:
    """Send (or dry-run) the draft on an approved action; log a ``send_draft`` action.

    Gates mirror the sequencer: master switch + postal address (dry-run otherwise),
    suppression check, and the signed unsubscribe link/footer on every email.
    """
    draft = (action.output_payload or {}).get("draft")
    if not draft or not action.prospect_id:
        return None
    prospect = await db.get(OutreachProspect, action.prospect_id)
    if prospect is None:
        return None

    send_enabled = settings.OUTREACH_SEND_ENABLED and bool(settings.OUTREACH_POSTAL_ADDRESS.strip())
    result: dict = {"source_action_id": action.id, "to": prospect.email}
    status = "auto"

    if await is_suppressed(db, prospect.email):
        result["sent"] = False
        result["reason"] = "suppressed"
        status = "blocked"
    elif not send_enabled:
        result.update(sent=False, dry_run=True)
    else:
        last = (await db.execute(
            select(OutreachMessage)
            .where(OutreachMessage.prospect_id == prospect.id, OutreachMessage.subject != "")
            .order_by(OutreachMessage.created_at.desc())
        )).scalars().first()
        subject = f"Re: {last.subject}" if last else "Following up"
        unsubscribe_url = unsubscribe_url_for(prospect.email)
        body = (
            f"{draft}\n\n--\n{settings.OUTREACH_POSTAL_ADDRESS.strip()}\n"
            f"Don't want these emails? One click and you're out: {unsubscribe_url}"
        )
        error = await send_outreach_email(
            to_email=prospect.email, subject=subject, body=body, unsubscribe_url=unsubscribe_url,
        )
        result.update(sent=error is None, subject=subject)
        if error:
            result["error"] = error
            status = "blocked"

    send_action = AgentAction(
        agent=action.agent, action_type="send_draft", prospect_id=prospect.id,
        status=status, input_payload={"source_action_id": action.id},
        output_payload=result, guardrail_flags=[],
    )
    db.add(send_action)
    await db.commit()
    await db.refresh(send_action)
    return send_action


async def handle_reply(db: AsyncSession, prospect: OutreachProspect, text: str) -> AgentAction:
    """Process one inbound reply and return the logged action."""
    label = classify_reply(text)
    first_name = prospect.contact_name.strip().split(" ")[0]
    output: dict = {"classification": label}
    status = "auto"
    flags: list[str] = []
    model: str | None = None
    prompt_version: str | None = None

    if label == "unsubscribe":
        email = prospect.email.lower()
        already = (await db.execute(
            select(OutreachSuppression).where(OutreachSuppression.email == email)
        )).scalars().first()
        if already is None:
            db.add(OutreachSuppression(email=email, reason="unsubscribe"))
        prospect.status = "unsubscribed"
        await _stop_enrollments(db, prospect.id)
        output["effect"] = "suppressed"
    elif label == "not_interested":
        prospect.status = "disqualified"
        await _stop_enrollments(db, prospect.id)
        await _mark_replied(db, prospect.id)
        output["effect"] = "disqualified"
    elif label == "out_of_office":
        output["effect"] = "none"
    else:
        # interested / objection / unknown: a human decides; drafts are queued.
        prospect.status = "replied"
        await _stop_enrollments(db, prospect.id)
        await _mark_replied(db, prospect.id)
        status = "pending_approval"
        if label == "interested":
            slots = propose_slots()
            output["draft"] = draft_booking_reply(first_name, slots)
            output["slots"] = [s.isoformat() for s in slots]
        elif label == "objection":
            generated = await llm.complete(
                _OBJECTION_SYSTEM,
                f"Approved facts:\n- " + "\n- ".join(APPROVED_FACTS.values())
                + f"\n\nProspect ({prospect.title or 'contact'} at {prospect.company}) wrote:\n{text[:1000]}",
            )
            if generated:
                output["draft"], model = generated
                prompt_version = PROMPT_VERSION
            else:
                output["draft"] = _objection_fallback(first_name)
        else:
            output["effect"] = "escalated_to_human"

        if "draft" in output:
            flags = check_claims(output["draft"])
            if flags:
                status = "blocked"

    action = AgentAction(
        agent="scheduling" if label == "interested" else "outreach",
        action_type=f"reply_{label}",
        prospect_id=prospect.id,
        status=status,
        input_payload={"reply_text": text[:2000]},
        output_payload=output,
        model=model,
        prompt_version=prompt_version,
        guardrail_flags=flags,
    )
    db.add(action)
    await db.commit()
    await db.refresh(action)
    return action
