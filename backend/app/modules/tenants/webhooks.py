"""HMAC-signed outbound webhook dispatcher for tenant events.

Supports:
    - decision.created
    - decision.review
    - bias.alert
"""
from __future__ import annotations

import hashlib
import hmac
import json
import logging
import time
from datetime import datetime, timezone
from typing import Any, Optional

import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.shared.db_models import TenantWebhook

logger = logging.getLogger(__name__)


def sign_payload(secret: str, timestamp: int, body: str) -> str:
    """Compute HMAC-SHA256 signature header: ``t=<ts>,v1=<hex>``."""
    signed = f"{timestamp}.{body}".encode("utf-8")
    digest = hmac.new(secret.encode("utf-8"), signed, hashlib.sha256).hexdigest()
    return f"t={timestamp},v1={digest}"


async def dispatch_webhook_event(
    db: AsyncSession,
    *,
    tenant_id: Optional[str],
    event_type: str,
    payload: dict[str, Any],
) -> int:
    """Deliver *payload* to all active webhooks for *tenant_id* subscribed to *event_type*.

    Returns the number of webhooks attempted. Delivery failures are logged
    and never raise into the caller's decisioning path.
    """
    if not tenant_id:
        return 0

    stmt = select(TenantWebhook).where(
        TenantWebhook.tenant_id == tenant_id,
        TenantWebhook.is_active == True,  # noqa: E712
    )
    hooks = (await db.execute(stmt)).scalars().all()
    matching = [h for h in hooks if event_type in (h.events or [])]
    if not matching:
        return 0

    envelope = {
        "event": event_type,
        "timestamp": datetime.now(tz=timezone.utc).isoformat(),
        "tenant_id": tenant_id,
        "data": payload,
    }
    body = json.dumps(envelope, sort_keys=True, separators=(",", ":"), default=str)
    ts = int(time.time())

    attempted = 0
    async with httpx.AsyncClient(timeout=3.0) as client:
        for hook in matching:
            attempted += 1
            sig = sign_payload(hook.secret, ts, body)
            try:
                resp = await client.post(
                    hook.url,
                    content=body,
                    headers={
                        "Content-Type": "application/json",
                        "X-AgentHive-Event": event_type,
                        "X-AgentHive-Signature": sig,
                    },
                )
                hook.last_delivery_at = datetime.now(tz=timezone.utc)
                hook.last_status_code = resp.status_code
            except Exception as exc:
                logger.warning(
                    "Webhook delivery failed",
                    extra={"webhook_id": hook.id, "event": event_type, "error": str(exc)},
                )
                hook.last_delivery_at = datetime.now(tz=timezone.utc)
                hook.last_status_code = 0

    return attempted
