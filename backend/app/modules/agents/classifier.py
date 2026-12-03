"""Deterministic reply classifier.

Rule-based on purpose: unsubscribe handling is a compliance obligation and
must never depend on an LLM.  Order matters: unsubscribe wins over everything.
"""
from __future__ import annotations

import re

LABELS = ("unsubscribe", "out_of_office", "not_interested", "interested", "objection", "unknown")

_RULES: list[tuple[str, re.Pattern[str]]] = [
    ("unsubscribe", re.compile(
        r"\b(unsubscribe|remove me|take me off|stop (emailing|contacting|sending)|do not contact"
        r"|don'?t contact|opt[- ]?out)\b", re.I)),
    ("out_of_office", re.compile(
        r"\b(out of (the )?office|on (annual )?leave|on vacation|auto[- ]?reply|automatic reply"
        r"|will return on|back on)\b", re.I)),
    ("not_interested", re.compile(
        r"\b(not interested|no thanks|no thank you|not a fit|not a priority|we'?re all set"
        r"|already have (a|an) )", re.I)),
    ("interested", re.compile(
        r"\b(interested|sounds good|let'?s (chat|talk|connect|schedule)|send (me )?(more|details|info)"
        r"|book|schedule|happy to (chat|talk|meet)|tell me more|set up a (call|time|meeting)|demo)\b", re.I)),
    ("objection", re.compile(
        r"\b(budget|too expensive|pricing|cost|timing|not now|next (quarter|year)|already (use|working)"
        r"|vendor|security review|compliance concern|how is this different|competitor)\b", re.I)),
]


def classify_reply(text: str) -> str:
    """Return one of ``LABELS`` for a prospect reply."""
    for label, pattern in _RULES:
        if pattern.search(text or ""):
            return label
    return "unknown"
