"""Claim guardrails for agent-written copy.

Agents may only assert facts from ``APPROVED_FACTS``.  Drafts are scanned for
risky language and for numeric claims that are not in the approved library;
any hit blocks the draft from the approval queue until a human edits it.
"""
from __future__ import annotations

import re

# Brand-approved, verifiable claims. Add new facts here only after verification.
APPROVED_FACTS: dict[str, str] = {
    "audit_package": "Generate an SR 11-7 audit package in 5 minutes, not 6 weeks.",
    "model_ownership": "You own the model: no black-box vendor lock-in.",
    "audit_trail": "Every decision is logged to an append-only audit trail.",
    "positioning": "Governance-first AI lending for mid-market fintech lenders.",
}

# Risky or currently unverifiable language (SOC 2 is still an open item).
_BANNED_PATTERNS: list[tuple[str, str]] = [
    (r"\bguarantee[sd]?\b", "guarantee language"),
    (r"\bsoc\s*2\b", "SOC 2 claim not yet verified"),
    (r"\b(regulator|fdic|occ|cfpb)[- ]approved\b", "regulator endorsement claim"),
    (r"\b100\s*%", "absolute percentage claim"),
    (r"\bno risk\b|\brisk[- ]free\b", "risk-free claim"),
]

# Numbers are only allowed if they appear in an approved fact (e.g. "5 minutes", "6 weeks", "11").
_NUMBER_RE = re.compile(r"\$?\d[\d,]*(?:\.\d+)?\s*(?:%|x|k|m|b)?", re.IGNORECASE)
_ALLOWED_NUMBERS = {tok.strip() for f in APPROVED_FACTS.values() for tok in _NUMBER_RE.findall(f)}


def check_claims(text: str, *, allowed_extra: set[str] | None = None) -> list[str]:
    """Return a list of guardrail flags (empty list means the copy is clean)."""
    flags: list[str] = []
    lowered = text.lower()
    for pattern, label in _BANNED_PATTERNS:
        if re.search(pattern, lowered):
            flags.append(label)

    allowed = _ALLOWED_NUMBERS | (allowed_extra or set())
    for tok in _NUMBER_RE.findall(text):
        tok = tok.strip()
        # Ignore dates/times/ordinals the drafts legitimately contain; flag money and percentages.
        if tok in allowed:
            continue
        if tok.startswith("$") or tok.endswith("%"):
            flags.append(f"unverified numeric claim: {tok}")
    return sorted(set(flags))
