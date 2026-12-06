"""Cryptographic hash-chaining & PII hygiene helpers for immutable audit trails."""
from __future__ import annotations

import hashlib
import json
from typing import Any, Optional

from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.shared.db_models import DecisionRecord

GENESIS_HASH = "0" * 64

_PII_KEYS = frozenset({
    "last_name",
    "first_name",
    "name",
    "full_name",
    "email",
    "phone",
    "ssn",
    "tax_id",
    "zip_code",
    "address",
    "dob",
    "date_of_birth",
    "applicant_ref",
})


def canonical_json(data: Any) -> str:
    return json.dumps(data, sort_keys=True, separators=(",", ":"), default=str)


def hash_payload(raw_dict: dict[str, Any]) -> str:
    """Return SHA-256 hex digest of the canonical raw request payload."""
    return hashlib.sha256(canonical_json(raw_dict).encode("utf-8")).hexdigest()


def redact_pii(raw_dict: dict[str, Any]) -> dict[str, Any]:
    """Return a copy of raw_dict with PII fields removed for safe DB persistence."""
    return {k: v for k, v in raw_dict.items() if k.lower() not in _PII_KEYS}


async def get_latest_record_hash(db: AsyncSession, tenant_id: Optional[str]) -> str:
    """Fetch the most recent record_hash in this tenant's DecisionRecord chain."""
    stmt = (
        select(DecisionRecord.record_hash)
        .where(
            DecisionRecord.tenant_id == tenant_id
            if tenant_id is not None
            else DecisionRecord.tenant_id.is_(None)
        )
        .where(DecisionRecord.record_hash.is_not(None))
        .order_by(desc(DecisionRecord.created_at))
        .limit(1)
    )
    latest = (await db.execute(stmt)).scalar_one_or_none()
    return latest or GENESIS_HASH


def compute_record_hash(prev_hash: str, record_fields: dict[str, Any]) -> str:
    """Compute SHA-256(prev_hash || canonical_json(record_fields))."""
    blob = f"{prev_hash}{canonical_json(record_fields)}"
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()
