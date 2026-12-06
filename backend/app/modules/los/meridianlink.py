"""MeridianLink LOS adapter — translates MeridianLink loan payloads to RuleSense."""
from __future__ import annotations

from typing import Literal, Optional

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import TenantContext, require_tenant_or_api_key
from app.database import get_db
from app.modules.underwriting.schemas import ReasonCode, UnderwritingRequest
from app.modules.underwriting.service import UnderwritingService

router = APIRouter()
_service = UnderwritingService()


class MeridianLinkBorrower(BaseModel):
    annual_income: float = Field(..., gt=0, le=999_999)
    employment_years: float = Field(..., ge=0, le=50)
    housing_type: Literal["own", "mortgage", "rent"] = Field(default="rent")
    credit_score: Optional[int] = Field(default=None, ge=300, le=850)
    income_stability_score: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    nsf_count_90d: Optional[int] = Field(default=None, ge=0, le=50)
    payment_consistency_ratio: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    zip_code: Optional[str] = Field(default=None, max_length=10)
    last_name: Optional[str] = Field(default=None, max_length=64)


class MeridianLinkDecisionRequest(BaseModel):
    loan_application_id: str = Field(..., min_length=1, max_length=128)
    borrower: MeridianLinkBorrower


class MeridianLinkDecisionResponse(BaseModel):
    loan_application_id: str
    decision_id: str
    status: Literal["Approved", "Declined", "ManualReview"]
    approved_amount: Optional[float] = None
    interest_rate: Optional[float] = None
    risk_segment: str
    adverse_action_reasons: list[ReasonCode] = Field(default_factory=list)
    model_version: str
    timestamp: str


_STATUS_MAP = {
    "approve": "Approved",
    "reject": "Declined",
    "review": "ManualReview",
}


@router.post(
    "/los/meridianlink/decision",
    response_model=MeridianLinkDecisionResponse,
    summary="MeridianLink LOS decisioning adapter",
    description=(
        "Accepts a MeridianLink-formatted loan application payload, runs RuleSense "
        "underwriting with full Audit Fabric persistence, and returns a MeridianLink-compatible "
        "status, terms, and Reg B adverse-action reasons."
    ),
)
async def meridianlink_decision(
    payload: MeridianLinkDecisionRequest,
    db: AsyncSession = Depends(get_db),
    tenant: TenantContext = Depends(require_tenant_or_api_key),
) -> MeridianLinkDecisionResponse:
    uw_req = UnderwritingRequest(
        income=payload.borrower.annual_income,
        employment_length=payload.borrower.employment_years,
        housing_status=payload.borrower.housing_type,
        credit_score=payload.borrower.credit_score,
        income_stability_score=payload.borrower.income_stability_score,
        nsf_count_90d=payload.borrower.nsf_count_90d,
        payment_consistency_ratio=payload.borrower.payment_consistency_ratio,
        zip_code=payload.borrower.zip_code,
        last_name=payload.borrower.last_name,
    )
    res = await _service.decide(uw_req, db, tenant_id=tenant.tenant_id)
    return MeridianLinkDecisionResponse(
        loan_application_id=payload.loan_application_id,
        decision_id=res.decision_id,
        status=_STATUS_MAP[res.decision],
        approved_amount=res.credit_limit,
        interest_rate=res.apr,
        risk_segment=res.risk_segment,
        adverse_action_reasons=res.reason_codes,
        model_version=res.audit.model_version,
        timestamp=res.audit.timestamp,
    )
