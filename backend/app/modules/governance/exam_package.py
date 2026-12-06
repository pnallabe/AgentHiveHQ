"""Exam-package generator — SR 11-7-style Model Validation Report (MVR).

Assembles a self-contained audit package from live system data:

    1. Model card / inventory        (from analytics MRM proxy model card)
    2. Decision audit trail          (tenant-scoped audit export records)
    3. Fair-lending / bias analysis  (four-fifths rule over income bands)
    4. Ongoing monitoring summary    (governance dashboard aggregates)
    5. Governance metadata           (versions, timestamps, chain of custody)

The output is a single JSON document structured to map onto the sections an
SR 11-7 validator or OCC/CFPB examiner asks for. It is generated on demand —
no stale PDFs, no manual assembly.

Mounted under the governance router:
    GET /api/governance/exam-package
"""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from typing import Any, Optional

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import get_logger
from app.modules.governance.service import GovernanceDashboardService

logger = get_logger(__name__)

_MVR_VERSION = "2.0.0"
_FRAMEWORK = "SR 26-2 (superseding SR 11-7 / OCC 2011-12) Supervisory Guidance on Model Risk Management"


def _utcnow_iso() -> str:
    return datetime.now(tz=timezone.utc).isoformat()


def _chain_digest(records: list[dict[str, Any]]) -> dict[str, Any]:
    """SHA-256 hash chain over the exported records, in export order.

    digest_i = SHA256(digest_{i-1} || canonical_json(record_i)). The head digest
    lets a reviewer prove the exported set was not altered after generation.
    This is tamper-evidence for the EXPORT only; it is not a database-level
    immutability control.
    """
    prev = "0" * 64
    for rec in records:
        blob = json.dumps(rec, sort_keys=True, separators=(",", ":"), default=str)
        prev = hashlib.sha256((prev + blob).encode()).hexdigest()
    return {
        "algorithm": "SHA-256 chain: digest_i = SHA256(digest_{i-1} || canonical_json(record_i))",
        "genesis": "0" * 64,
        "record_count": len(records),
        "head_digest": prev,
    }


def _section_model_inventory(dashboard: dict[str, Any]) -> dict[str, Any]:
    """Section 1 — Model inventory & intended use (SR 11-7 §III)."""
    return {
        "model_name": "RuleSense Underwriting Engine",
        "model_type": (
            "Deterministic policy rules followed by a monotonic HistGradientBoostingClassifier "
            "approval-probability model (scikit-learn); SHAP TreeExplainer attributions"
        ),
        "genai_scope_note": (
            "AI Copilot is strictly narrative-only (post-decisioning explanation) and never "
            "alters credit outcomes, aligning with SR 26-2 GenAI scope boundaries."
        ),
        "training_data": (
            "Bundled reference model trained on a synthetic dataset. It demonstrates the "
            "governance workflow and has NOT been validated on a lender's own portfolio; "
            "production reliance requires institution-specific development and validation."
        ),
        "intended_use": (
            "Consumer credit underwriting decision support for prime, near-prime, and "
            "thin-file applicants. Produces approve/reject/review decisions, credit limit, "
            "and APR with SHAP-derived principal adverse-action reasons (up to four)."
        ),
        "owner": "Head of Model Risk",
        "developer": "AgentHive RuleSense team",
        "deployment_mode": "Cloud Run managed API, tenant-scoped",
        "data_sources": [
            "Applicant-supplied income, employment length, housing status",
            "Applicant-supplied credit score (imputed when absent; thin-file flag recorded)",
        ],
        "segments_observed": dashboard.get("decisions_by_segment", {}),
    }


def _section_validation(dashboard: dict[str, Any], bias: dict[str, Any]) -> dict[str, Any]:
    """Section 2 — Validation evidence: performance + fair-lending testing."""
    return {
        "performance_monitoring": {
            "period": dashboard.get("period"),
            "total_decisions": dashboard.get("total_decisions"),
            "approval_rate": dashboard.get("approval_rate"),
            "approval_rate_by_segment": dashboard.get("approval_rate_by_segment"),
            "approval_rate_trend": dashboard.get("approval_rate_by_day"),
            "average_credit_limit": dashboard.get("average_credit_limit"),
            "average_apr": dashboard.get("average_apr"),
        },
        "fair_lending_testing": {
            "methodology": "Four-fifths (80%) rule across income bands (proxy analysis)",
            "adverse_impact_ratio": bias.get("adverse_impact_ratio"),
            "disparate_impact_flag": bias.get("disparate_impact_flag"),
            "threshold": bias.get("disparate_impact_threshold"),
            "sufficient_data": bias.get("sufficient_data"),
            "analysis_note": bias.get("analysis_note"),
            "income_band_analysis": bias.get("income_band_analysis"),
            "bisg_proxy_analysis": bias.get("bisg_proxy_analysis"),
            "disclaimer": bias.get("disclaimer"),
            "limitations": (
                "Protected-class (ECOA / Reg B) disparate-impact testing uses optional "
                "BISG demographic proxy estimation when ZIP/surname are supplied (without "
                "persisting PII) alongside income-band parity."
            ),
        },
        "explainability": {
            "method": "SHAP (SHapley Additive exPlanations) per-decision feature attribution",
            "top_reason_codes": dashboard.get("top_reason_codes"),
            "adverse_action_codes": (
                "Model-path declines carry up to four principal reasons derived from the most "
                "negative SHAP contributions; rule-path declines carry the triggering rule's reason"
            ),
        },
    }


def _section_governance(audit_records: list[dict[str, Any]]) -> dict[str, Any]:
    """Section 3 — Governance, controls & audit trail (SR 11-7 §IV–V)."""
    return {
        "audit_trail": {
            "record_count": len(audit_records),
            "db_hash_chain_enabled": True,
            "chain_of_custody": (
                "Append-only decision log with write-time SHA-256 hash chaining "
                "(prev_hash -> record_hash) and input_payload_hash on every DecisionRecord, "
                "plus export-time SHA-256 chain in `export_integrity`."
            ),
            "export_integrity": _chain_digest(audit_records),
            "sample_records": audit_records[:25],
        },
        "controls": [
            "Every decision persisted with model artifact hash, input_payload_hash, PII-redacted features, and SHAP values",
            "Write-time SHA-256 hash chaining across DecisionRecord rows per tenant",
            "Tenant-scoped access control — members can only export their own records",
            "Demo-mode records excluded from all governance metrics",
            "On-demand adverse-impact test (income bands + BISG proxy) with automated flag below 0.80",
            "Append-only DecisionOverride audit trail for human-in-the-loop manual reviews",
        ],
    }


async def build_exam_package(
    db: AsyncSession,
    *,
    tenant_id: Optional[str],
    tenant_slug: str,
    exported_by: str,
    audit_records: list[dict[str, Any]],
) -> dict[str, Any]:
    """Assemble the full exam package from live governance data."""
    service = GovernanceDashboardService()
    dashboard = await service.get(db=db, period="last_90_days", tenant_id=tenant_id)
    bias = await service.bias_report(db=db, tenant_id=tenant_id)

    package = {
        "report_type": "Model Validation Report (MVR) — Exam Package",
        "framework": _FRAMEWORK,
        "mvr_version": _MVR_VERSION,
        "generated_at": _utcnow_iso(),
        "generated_by": "AgentHive Audit Fabric (automated)",
        "tenant": {
            "slug": tenant_slug,
            "exported_by": exported_by,
        },
        "sections": {
            "1_model_inventory": _section_model_inventory(dashboard),
            "2_validation_evidence": _section_validation(dashboard, bias),
            "3_governance_controls": _section_governance(audit_records),
        },
        "attestation": (
            "This package was generated programmatically from the live AgentHive "
            "decisioning system. All metrics, audit records, and bias analyses are "
            "derived from persisted production data as of the generation timestamp."
        ),
    }

    logger.info(
        "Exam package generated",
        extra={
            "tenant": tenant_slug,
            "decisions": dashboard.get("total_decisions"),
            "audit_records": len(audit_records),
        },
    )
    return package
