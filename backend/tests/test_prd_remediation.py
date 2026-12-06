"""Verification tests for PRD Gap Analysis remediations."""
from __future__ import annotations

import pytest
from httpx import AsyncClient
from sqlalchemy import select

from app.modules.tenants.webhooks import sign_payload
from app.shared.audit_hash import GENESIS_HASH
from app.shared.bisg_proxy import estimate_bisg_group
from app.shared.db_models import AuditLog, DecisionOverride, DecisionRecord


class TestAuditImmutabilityAndPII:
    @pytest.mark.asyncio
    async def test_decision_has_hash_chain_and_pii_redacted(
        self, client: AsyncClient, db_session,
    ):
        payload = {
            "income": 85_000,
            "employment_length": 4.0,
            "housing_status": "mortgage",
            "credit_score": 710,
            "income_stability_score": 0.9,
            "nsf_count_90d": 0,
            "payment_consistency_ratio": 0.95,
            "zip_code": "94107",
            "last_name": "Garcia",
        }
        r1 = await client.post("/api/underwriting/decision", json=payload)
        assert r1.status_code == 200
        d1_id = r1.json()["decision_id"]

        r2 = await client.post("/api/underwriting/decision", json=payload)
        assert r2.status_code == 200
        d2_id = r2.json()["decision_id"]

        rec1 = (
            await db_session.execute(select(DecisionRecord).where(DecisionRecord.id == d1_id))
        ).scalar_one()
        rec2 = (
            await db_session.execute(select(DecisionRecord).where(DecisionRecord.id == d2_id))
        ).scalar_one()

        assert rec1.input_payload_hash and len(rec1.input_payload_hash) == 64
        assert rec1.prev_hash == GENESIS_HASH
        assert rec1.record_hash and len(rec1.record_hash) == 64
        assert rec2.prev_hash == rec1.record_hash
        # PII stripped from persisted input_payload
        assert "zip_code" not in rec1.input_payload
        assert "last_name" not in rec1.input_payload

        # BISG proxy group recorded in AuditLog metadata without PII
        audit1 = (
            await db_session.execute(
                select(AuditLog).where(AuditLog.decision_id == d1_id)
            )
        ).scalar_one()
        assert audit1.metadata_.get("bisg_proxy_group") == "Hispanic"


class TestHumanOverrideAndGovernance:
    @pytest.mark.asyncio
    async def test_human_override_appends_record_without_mutating_decision(
        self, client: AsyncClient, db_session,
    ):
        r = await client.post(
            "/api/underwriting/decision",
            json={
                "income": 32_000,
                "employment_length": 1.0,
                "housing_status": "rent",
                "credit_score": None,
            },
        )
        assert r.status_code == 200
        data = r.json()
        assert data["decision"] == "review"
        decision_id = data["decision_id"]

        ov = await client.post(
            f"/api/underwriting/decisions/{decision_id}/override",
            json={
                "override_decision": "approve",
                "reason_code": "VERIFIED_INCOME_DOCS",
                "rationale": "Applicant provided 12 months of verified bank statements.",
            },
        )
        assert ov.status_code == 201
        assert ov.json()["original_decision"] == "review"
        assert ov.json()["override_decision"] == "approve"

        rec = (
            await db_session.execute(
                select(DecisionRecord).where(DecisionRecord.id == decision_id)
            )
        ).scalar_one()
        assert rec.decision == "review"  # Original record stays immutable

        ov_row = (
            await db_session.execute(
                select(DecisionOverride).where(DecisionOverride.decision_id == decision_id)
            )
        ).scalar_one()
        assert ov_row.reason_code == "VERIFIED_INCOME_DOCS"

    @pytest.mark.asyncio
    async def test_models_readiness_and_bias_bisg(self, client: AsyncClient):
        models_res = await client.get("/api/governance/models")
        assert models_res.status_code == 200
        assert len(models_res.json()["models"]) >= 1

        readiness_res = await client.get("/api/governance/readiness")
        assert readiness_res.status_code == 200
        assert "score" in readiness_res.json()
        assert "SR 26-2" in readiness_res.json()["framework"]

        bias_res = await client.get("/api/governance/bias-report")
        assert bias_res.status_code == 200
        assert "bisg_proxy_analysis" in bias_res.json()


class TestLOSAndWebhooks:
    @pytest.mark.asyncio
    async def test_meridianlink_adapter(self, client: AsyncClient):
        r = await client.post(
            "/api/v1/los/meridianlink/decision",
            json={
                "loan_application_id": "ML-2026-001",
                "borrower": {
                    "annual_income": 95_000,
                    "employment_years": 5.0,
                    "housing_type": "own",
                    "credit_score": 740,
                },
            },
        )
        assert r.status_code == 200
        body = r.json()
        assert body["loan_application_id"] == "ML-2026-001"
        assert body["status"] == "Approved"

    def test_webhook_hmac_signature_and_bisg_helper(self):
        sig = sign_payload("whsec_test", 1700000000, '{"event":"decision.created"}')
        assert sig.startswith("t=1700000000,v1=")
        assert len(sig.split("v1=")[1]) == 64
        assert estimate_bisg_group(last_name="Patel", zip_code="94107") == "Asian_PI"
