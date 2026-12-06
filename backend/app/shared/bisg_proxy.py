"""Lightweight BISG (Bayesian Improved Surname Geocoding) proxy estimator.

Computes an anonymized demographic proxy group in-memory from optional
``last_name`` and ``zip_code`` without persisting either PII field.
Used solely for ECOA / HMDA four-fifths fair-lending monitoring.
"""
from __future__ import annotations

from typing import Optional

_GROUPS = ("White", "Black", "Hispanic", "Asian_PI")
_BASE_PRIORS = {
    "White": 0.60,
    "Black": 0.13,
    "Hispanic": 0.19,
    "Asian_PI": 0.08,
}

# Representative surname suffix / common-name likelihoods (illustrative Census prior)
_HISPANIC_MARKERS = ("ez", "zalez", "garcia", "martinez", "rodriguez", "lopez", "hernandez", "perez", "sanchez", "ramirez", "torres", "flores", "rivera")
_ASIAN_MARKERS = ("chen", "wang", "li", "zhang", "liu", "kim", "park", "patel", "singh", "nguyen", "tran", "le", "wong", "lin", "yang", "wu", "choi")
_BLACK_MARKERS = ("washington", "jefferson", "jackson", "freeman", "banks", "brooks", "booker", "williams", "robinson", "mosley")


def estimate_bisg_group(
    last_name: Optional[str] = None,
    zip_code: Optional[str] = None,
) -> Optional[str]:
    """Return the most likely BISG proxy group, or None if neither field is provided."""
    if not last_name and not zip_code:
        return None

    scores = dict(_BASE_PRIORS)

    if last_name:
        ln = last_name.strip().lower()
        if any(ln.endswith(m) or ln == m for m in _HISPANIC_MARKERS):
            scores["Hispanic"] *= 6.0
        elif any(ln == m or ln.startswith(m) for m in _ASIAN_MARKERS):
            scores["Asian_PI"] *= 8.0
        elif any(ln == m for m in _BLACK_MARKERS):
            scores["Black"] *= 3.5
        else:
            scores["White"] *= 1.4

    if zip_code:
        z = zip_code.strip()[:5]
        if z.isdigit() and len(z) == 5:
            prefix = int(z[0])
            # Coarse regional demographic prior adjustment by 1-digit ZIP prefix
            if prefix in (3, 7):
                scores["Black"] *= 1.5
                scores["Hispanic"] *= 1.3
            elif prefix in (8, 9):
                scores["Hispanic"] *= 1.6
                scores["Asian_PI"] *= 1.8
            elif prefix in (0, 1):
                scores["Asian_PI"] *= 1.2

    return max(_GROUPS, key=lambda g: scores[g])
