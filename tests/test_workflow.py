import asyncio
from typing import Any, Dict

import pytest
from temporalio import activity
from temporalio.testing import WorkflowEnvironment
from temporalio.worker import Worker

from app.activities.underwriting_activities import evaluate_underwriting_rules
from app.workflows.underwriting_workflow import UnderwritingWorkflow


@activity.defn(name="extract_document_with_ai")
async def mock_extract_high_confidence(payload: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "applicant_name": "Budi Santoso",
        "national_id_nik": "3273011205900001",
        "monthly_income_idr": 25_000_000.0,
        "existing_monthly_debt_idr": 2_000_000.0,
        "employment_status": "PERMANENT",
        "confidence_score": 0.99,
        "extraction_notes": "Verified payslip.",
        "total_tokens": 350,
    }


@activity.defn(name="extract_document_with_ai")
async def mock_extract_low_confidence(payload: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "applicant_name": "Andi Pratama",
        "national_id_nik": None,
        "monthly_income_idr": 12_000_000.0,
        "existing_monthly_debt_idr": 0.0,
        "employment_status": "UNKNOWN",
        "confidence_score": 0.42,
        "extraction_notes": "Blurry OCR scan, estimated salary range.",
        "total_tokens": 320,
    }


@pytest.mark.asyncio
async def test_workflow_auto_approve():
    async with await WorkflowEnvironment.start_time_skipping() as env:
        async with Worker(
            env.client,
            task_queue="test-underwriting-queue",
            workflows=[UnderwritingWorkflow],
            activities=[mock_extract_high_confidence, evaluate_underwriting_rules],
        ):
            result = await env.client.execute_workflow(
                UnderwritingWorkflow.run,
                {
                    "application_no": "APP-TEST-001",
                    "requested_loan_amount": 100_000_000,
                    "tenor_months": 36,
                    "document_text": "Official payslip text for Budi Santoso.",
                },
                id="wf-test-001",
                task_queue="test-underwriting-queue",
            )

            assert result["final_decision"] == "AUTO_APPROVED"
            assert result["human_decision"] is None
            assert result["evaluation"]["requires_human_review"] is False


@pytest.mark.asyncio
async def test_workflow_human_in_the_loop_signal():
    async with await WorkflowEnvironment.start_time_skipping() as env:
        async with Worker(
            env.client,
            task_queue="test-underwriting-queue",
            workflows=[UnderwritingWorkflow],
            activities=[mock_extract_low_confidence, evaluate_underwriting_rules],
        ):
            handle = await env.client.start_workflow(
                UnderwritingWorkflow.run,
                {
                    "application_no": "APP-TEST-002",
                    "requested_loan_amount": 150_000_000,
                    "tenor_months": 36,
                    "document_text": "Blurry document text for Andi Pratama.",
                },
                id="wf-test-002",
                task_queue="test-underwriting-queue",
            )

            state = {}
            for _ in range(30):
                state = await handle.query(UnderwritingWorkflow.get_status)
                if state["status"] == "WAITING_HUMAN_REVIEW":
                    break
                await asyncio.sleep(0.1)

            assert state["status"] == "WAITING_HUMAN_REVIEW"

            await handle.signal(
                UnderwritingWorkflow.submit_human_review,
                {
                    "approved": True,
                    "reviewer_name": "Dikri Syarif",
                    "notes": "Verified original payslip.",
                },
            )

            final_result = await handle.result()
            assert final_result["final_decision"] == "APPROVED_BY_UNDERWRITER"
            assert final_result["human_decision"]["reviewer_name"] == "Dikri Syarif"
