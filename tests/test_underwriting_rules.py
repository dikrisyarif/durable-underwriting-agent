import pytest
from app.activities.underwriting_activities import evaluate_underwriting_rules


@pytest.mark.asyncio
async def test_auto_approved_clean_applicant():
    payload = {
        "requested_loan_amount": 100_000_000,
        "tenor_months": 36,
        "extracted": {
            "monthly_income_idr": 25_000_000,
            "existing_monthly_debt_idr": 2_000_000,
            "employment_status": "PERMANENT",
            "confidence_score": 0.98,
        },
    }
    result = await evaluate_underwriting_rules(payload)
    assert result["recommendation"] == "AUTO_APPROVED"
    assert result["requires_human_review"] is False
    assert result["flags"] == []
    assert result["dti_ratio"] < 0.35


@pytest.mark.asyncio
async def test_auto_rejected_high_dti_high_confidence():
    payload = {
        "requested_loan_amount": 200_000_000,
        "tenor_months": 24,
        "extracted": {
            "monthly_income_idr": 12_000_000,
            "existing_monthly_debt_idr": 3_000_000,
            "employment_status": "PERMANENT",
            "confidence_score": 0.95,
        },
    }
    result = await evaluate_underwriting_rules(payload)
    assert result["recommendation"] == "AUTO_REJECTED"
    assert result["requires_human_review"] is False
    assert any("HIGH_DTI_RATIO" in flag for flag in result["flags"])


@pytest.mark.asyncio
async def test_manual_review_triggered_by_low_confidence():
    payload = {
        "requested_loan_amount": 80_000_000,
        "tenor_months": 36,
        "extracted": {
            "monthly_income_idr": 20_000_000,
            "existing_monthly_debt_idr": 0,
            "employment_status": "PERMANENT",
            "confidence_score": 0.65,
        },
    }
    result = await evaluate_underwriting_rules(payload)
    assert result["recommendation"] == "MANUAL_REVIEW_REQUIRED"
    assert result["requires_human_review"] is True
    assert any("LOW_AI_CONFIDENCE" in flag for flag in result["flags"])


@pytest.mark.asyncio
async def test_manual_review_triggered_by_borderline_dti_and_unknown_employment():
    payload = {
        "requested_loan_amount": 150_000_000,
        "tenor_months": 36,
        "extracted": {
            "monthly_income_idr": 12_000_000,
            "existing_monthly_debt_idr": 0,
            "employment_status": "UNKNOWN",
            "confidence_score": 0.90,
        },
    }
    result = await evaluate_underwriting_rules(payload)
    assert result["recommendation"] == "MANUAL_REVIEW_REQUIRED"
    assert result["requires_human_review"] is True
    assert "UNVERIFIED_EMPLOYMENT" in result["flags"]
    assert any("BORDERLINE_DTI_RATIO" in flag for flag in result["flags"])
