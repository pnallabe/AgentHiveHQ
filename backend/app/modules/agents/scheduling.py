"""Scheduling agent (MVP): propose meeting slots and draft the booking reply.

No calendar API yet: slots are generated from business-day defaults and the
booking link is ``OUTREACH_BOOKING_URL``.  Replace ``propose_slots`` with a
Google/Outlook free-busy lookup in the next phase.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from app.core.config import settings

_SLOT_HOUR_UTC = 15  # 11:00 ET / 8:00 PT


def propose_slots(now: datetime | None = None, count: int = 3) -> list[datetime]:
    """Next ``count`` business days (starting 2 days out) at a fixed hour, UTC."""
    day = (now or datetime.now(tz=timezone.utc)).replace(
        hour=_SLOT_HOUR_UTC, minute=0, second=0, microsecond=0,
    )
    slots: list[datetime] = []
    day += timedelta(days=2)
    while len(slots) < count:
        if day.weekday() < 5:
            slots.append(day)
        day += timedelta(days=1)
    return slots


def draft_booking_reply(first_name: str, slots: list[datetime]) -> str:
    options = "\n".join(f"  - {s.strftime('%a %b %d, %H:%M UTC')}" for s in slots)
    link = settings.OUTREACH_BOOKING_URL
    link_line = f"\nOr pick any time that suits you: {link}" if link else ""
    return (
        f"Hi {first_name},\n\n"
        "Thanks for the reply. Happy to walk you through how teams generate an SR 11-7 "
        "audit package in 5 minutes, not 6 weeks.\n\n"
        f"A few times that work on my side:\n{options}{link_line}\n\n"
        f"{settings.OUTREACH_FROM_NAME}"
    )
