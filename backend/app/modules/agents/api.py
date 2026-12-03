"""Admin API for the AI sales agents.

Mounted at /api/v1/agents (all routes require X-Outreach-Admin-Key).

    POST /admin/replies                 — classify + act on a prospect reply
    GET  /admin/actions                 — audit log / approval queue
    POST /admin/actions/{id}/approve    — approve a pending draft
    POST /admin/actions/{id}/reject     — reject a pending draft
    POST /admin/decks/{prospect_id}     — generate a per-lead PPTX
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.modules.agents.deck import build_deck, deck_outline
from app.modules.agents.guardrails import check_claims
from app.modules.agents.orchestrator import handle_reply, send_approved_draft
from app.modules.outreach.api import require_outreach_admin
from app.shared.db_models import AgentAction, OutreachProspect

router = APIRouter(dependencies=[Depends(require_outreach_admin)])

_PPTX = "application/vnd.openxmlformats-officedocument.presentationml.presentation"


class ReplyIn(BaseModel):
    prospect_id: str
    text: str = Field(min_length=1, max_length=5000)


class DecisionIn(BaseModel):
    decided_by: str = Field(min_length=1, max_length=128)


class ActionOut(BaseModel):
    model_config = {"from_attributes": True}

    id: str
    created_at: datetime
    agent: str
    action_type: str
    prospect_id: Optional[str]
    status: str
    input_payload: dict[str, Any]
    output_payload: dict[str, Any]
    model: Optional[str]
    prompt_version: Optional[str]
    guardrail_flags: list[str]
    decided_by: Optional[str]
    decided_at: Optional[datetime]


async def _get_prospect(db: AsyncSession, prospect_id: str) -> OutreachProspect:
    prospect = await db.get(OutreachProspect, prospect_id)
    if prospect is None:
        raise HTTPException(status_code=404, detail="Prospect not found")
    return prospect


@router.post("/admin/replies", response_model=ActionOut)
async def process_reply(payload: ReplyIn, db: AsyncSession = Depends(get_db)) -> AgentAction:
    prospect = await _get_prospect(db, payload.prospect_id)
    return await handle_reply(db, prospect, payload.text)


@router.get("/admin/actions", response_model=list[ActionOut])
async def list_actions(
    status: Optional[str] = None, agent: Optional[str] = None, limit: int = 100,
    db: AsyncSession = Depends(get_db),
) -> list[AgentAction]:
    q = select(AgentAction).order_by(AgentAction.created_at.desc()).limit(min(limit, 500))
    if status:
        q = q.where(AgentAction.status == status)
    if agent:
        q = q.where(AgentAction.agent == agent)
    return list((await db.execute(q)).scalars().all())


async def _decide(db: AsyncSession, action_id: str, decision: str, decided_by: str) -> AgentAction:
    action = await db.get(AgentAction, action_id)
    if action is None:
        raise HTTPException(status_code=404, detail="Action not found")
    if action.status != "pending_approval":
        raise HTTPException(status_code=409, detail=f"Action is {action.status}, not pending_approval")
    action.status = decision
    action.decided_by = decided_by
    action.decided_at = datetime.now(tz=timezone.utc)
    await db.commit()
    await db.refresh(action)
    return action


@router.post("/admin/actions/{action_id}/approve", response_model=ActionOut)
async def approve_action(
    action_id: str, payload: DecisionIn, db: AsyncSession = Depends(get_db),
) -> AgentAction:
    action = await _decide(db, action_id, "approved", payload.decided_by)
    await send_approved_draft(db, action)  # dry-run unless sending is enabled
    return action


@router.post("/admin/actions/{action_id}/reject", response_model=ActionOut)
async def reject_action(
    action_id: str, payload: DecisionIn, db: AsyncSession = Depends(get_db),
) -> AgentAction:
    return await _decide(db, action_id, "rejected", payload.decided_by)


@router.post("/admin/decks/{prospect_id}")
async def generate_deck(prospect_id: str, db: AsyncSession = Depends(get_db)) -> Response:
    prospect = await _get_prospect(db, prospect_id)
    text = "\n".join(f"{t}\n" + "\n".join(b) for t, b in deck_outline(prospect))
    flags = check_claims(text)
    action = AgentAction(
        agent="deck", action_type="generate_deck", prospect_id=prospect.id,
        status="blocked" if flags else "auto",
        input_payload={"company": prospect.company},
        output_payload={"slides": len(deck_outline(prospect))},
        guardrail_flags=flags,
    )
    db.add(action)
    await db.commit()
    if flags:
        raise HTTPException(status_code=422, detail={"guardrail_flags": flags})
    filename = f"agenthive-{prospect.id[:8]}.pptx"
    return Response(
        content=build_deck(prospect), media_type=_PPTX,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
