"""Deck agent (MVP): build a per-lead PPTX from the approved fact library.

Content comes only from ``guardrails.APPROVED_FACTS`` plus the prospect's own
record (company, title, segment, rep notes), so nothing in the deck is
model-invented.
"""
from __future__ import annotations

import io

from pptx import Presentation
from pptx.util import Pt

from app.modules.agents.guardrails import APPROVED_FACTS
from app.shared.db_models import OutreachProspect


def deck_outline(prospect: OutreachProspect) -> list[tuple[str, list[str]]]:
    """Slide titles and bullets for a prospect (also used for guardrail checks)."""
    first_name = prospect.contact_name.strip().split(" ")[0]
    context = [f"Prepared for {prospect.contact_name}, {prospect.title or 'Model Risk'}"]
    if prospect.aum_band:
        context.append(f"Segment: {prospect.segment} ({prospect.aum_band})")
    if prospect.notes:
        context.append(f"What we noted: {prospect.notes.strip()[:200]}")
    return [
        (f"AgentHive for {prospect.company}", [APPROVED_FACTS["positioning"], *context]),
        ("The exam-prep problem", [
            f"{first_name}, model risk exams mean assembling code, decision logs and fairness tests.",
            "Most teams do it by hand, under deadline.",
        ]),
        ("Audit-ready by default", [APPROVED_FACTS["audit_package"], APPROVED_FACTS["audit_trail"]]),
        ("You own the model", [APPROVED_FACTS["model_ownership"]]),
        ("Next step", ["A 30-minute walkthrough on your own use case."]),
    ]


def build_deck(prospect: OutreachProspect) -> bytes:
    """Render the prospect's deck and return the PPTX bytes."""
    prs = Presentation()
    for i, (title, bullets) in enumerate(deck_outline(prospect)):
        layout = prs.slide_layouts[0 if i == 0 else 1]
        slide = prs.slides.add_slide(layout)
        slide.shapes.title.text = title
        body = slide.placeholders[1]
        frame = body.text_frame
        frame.clear()
        for j, line in enumerate(bullets):
            para = frame.paragraphs[0] if j == 0 else frame.add_paragraph()
            para.text = line
            para.font.size = Pt(20 if i else 18)
    buf = io.BytesIO()
    prs.save(buf)
    return buf.getvalue()
