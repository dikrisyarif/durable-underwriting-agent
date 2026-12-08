from typing import Literal, Optional
from pydantic import BaseModel, Field


class UnderwritingRequest(BaseModel):
    application_no: str = Field(..., example="APP-2026-901")
    requested_loan_amount: float = Field(..., gt=0, example=150000000)
    tenor_months: int = Field(..., ge=6, le=60, example=36)
    document_text: str = Field(
        ...,
        min_length=20,
        description="Raw OCR text from payslip, bank statement, or application form",
    )


class ExtractedFinancialData(BaseModel):
    applicant_name: str
    national_id_nik: Optional[str] = None
    monthly_income_idr: float = Field(..., ge=0)
    existing_monthly_debt_idr: float = Field(..., ge=0)
    employment_status: Literal["PERMANENT", "CONTRACT", "SELF_EMPLOYED", "UNKNOWN"]
    confidence_score: float = Field(
        ...,
        ge=0.0,
        le=1.0,
        description="Model confidence in extracted numbers (0.0 - 1.0). Lower if text is ambiguous or incomplete.",
    )
    extraction_notes: str


class HumanReviewSignal(BaseModel):
    approved: bool
    reviewer_name: str = Field(..., min_length=2)
    notes: str = ""
