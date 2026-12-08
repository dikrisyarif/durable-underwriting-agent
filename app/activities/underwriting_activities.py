import logging
import os
from typing import Any, Dict

from google import genai
from google.genai import types
from temporalio import activity

from app.guardrails.pii_redactor import redact_pii
from app.models.schemas import ExtractedFinancialData

logger = logging.getLogger(__name__)


@activity.defn
async def extract_document_with_ai(payload: Dict[str, Any]) -> Dict[str, Any]:
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise ValueError("GEMINI_API_KEY is missing in environment variables.")

    model_name = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
    document_text = payload["document_text"]

    logger.info(
        "Extracting underwriting document for %s | Redacted snippet: %s",
        payload["application_no"],
        redact_pii(document_text)[:200],
    )

    client = genai.Client(api_key=api_key)
    prompt = f"""
You are a senior credit underwriting document extractor for an Indonesian multifinance company.
Extract structured financial data from the following OCR document text.

Rules:
- Convert all monetary amounts to pure numeric IDR (e.g., 15 juta -> 15000000).
- If existing monthly debt is not mentioned, set it to 0.
- Set `confidence_score` between 0.0 and 1.0. If the text is blurry, contradictory, missing income proof, or says "estimated/approx/unclear", lower `confidence_score` below 0.80 and explain why in `extraction_notes`.

Document Text:
---
{document_text}
---
""".strip()

    response = client.models.generate_content(
        model=model_name,
        contents=prompt,
        config=types.GenerateContentConfig(
            temperature=0.0,
            response_mime_type="application/json",
            response_schema=ExtractedFinancialData,
        ),
    )

    extracted = ExtractedFinancialData.model_validate_json(response.text)
    total_tokens = (
        response.usage_metadata.total_token_count
        if response.usage_metadata and response.usage_metadata.total_token_count
        else 0
    )

    result = extracted.model_dump()
    result["total_tokens"] = total_tokens
    return result


@activity.defn
async def evaluate_underwriting_rules(payload: Dict[str, Any]) -> Dict[str, Any]:
    extracted = payload["extracted"]
    loan_amount = float(payload["requested_loan_amount"])
    tenor_months = int(payload["tenor_months"])

    monthly_income = float(extracted["monthly_income_idr"])
    existing_debt = float(extracted["existing_monthly_debt_idr"])
    confidence = float(extracted["confidence_score"])

    estimated_installment = (loan_amount * (1 + 0.10 * (tenor_months / 12))) / tenor_months

    if monthly_income <= 0:
        dti_ratio = 1.0
    else:
        dti_ratio = round((existing_debt + estimated_installment) / monthly_income, 4)

    flags = []
    if confidence < 0.85:
        flags.append(f"LOW_AI_CONFIDENCE ({confidence:.2f} < 0.85)")
    if dti_ratio > 0.50:
        flags.append(f"HIGH_DTI_RATIO ({dti_ratio:.2%})")
    elif dti_ratio > 0.35:
        flags.append(f"BORDERLINE_DTI_RATIO ({dti_ratio:.2%})")
    if extracted["employment_status"] == "UNKNOWN":
        flags.append("UNVERIFIED_EMPLOYMENT")

    if dti_ratio > 0.50 and confidence >= 0.85:
        recommendation = "AUTO_REJECTED"
        requires_human_review = False
    elif confidence < 0.85 or dti_ratio > 0.35 or extracted["employment_status"] == "UNKNOWN":
        recommendation = "MANUAL_REVIEW_REQUIRED"
        requires_human_review = True
    else:
        recommendation = "AUTO_APPROVED"
        requires_human_review = False

    return {
        "estimated_monthly_installment_idr": round(estimated_installment, 2),
        "dti_ratio": dti_ratio,
        "flags": flags,
        "recommendation": recommendation,
        "requires_human_review": requires_human_review,
    }
