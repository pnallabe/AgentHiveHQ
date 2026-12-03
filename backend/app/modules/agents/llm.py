"""Provider-agnostic text generation for agents.

Returns ``None`` when no provider is configured or the call fails, so callers
always have a deterministic template fallback (agents stay testable offline).
Tests monkeypatch ``complete``.
"""
from __future__ import annotations

import asyncio
import os
from typing import Optional

from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)

GEMINI_MODEL = "gemini-2.0-flash"


async def complete(system: str, prompt: str, *, max_tokens: int = 400) -> Optional[tuple[str, str]]:
    """Return ``(text, model_name)`` or ``None`` if no LLM is available."""
    key = getattr(settings, "GEMINI_API_KEY", "") or os.environ.get("GEMINI_API_KEY", "")
    if not key:
        return None
    try:
        import google.generativeai as genai  # noqa: PLC0415

        genai.configure(api_key=key)
        model = genai.GenerativeModel(
            model_name=GEMINI_MODEL,
            system_instruction=system,
            generation_config=genai.GenerationConfig(temperature=0.4, max_output_tokens=max_tokens),
        )
        response = await asyncio.to_thread(model.generate_content, prompt)
        return response.text.strip(), GEMINI_MODEL
    except Exception as exc:  # noqa: BLE001 — fall back to templates
        logger.warning("Agent LLM call failed", extra={"error": str(exc)})
        return None
