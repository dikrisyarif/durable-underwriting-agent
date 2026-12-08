from datetime import timedelta
from typing import Any, Dict, Optional

from temporalio import workflow
from temporalio.common import RetryPolicy

with workflow.unsafe.imports_passed_through():
    from app.activities.underwriting_activities import (
        evaluate_underwriting_rules,
        extract_document_with_ai,
    )


@workflow.defn
class UnderwritingWorkflow:
    def __init__(self) -> None:
        self._status: str = "STARTED"
        self._extracted: Optional[Dict[str, Any]] = None
        self._evaluation: Optional[Dict[str, Any]] = None
        self._human_decision: Optional[Dict[str, Any]] = None

    @workflow.signal
    async def submit_human_review(self, decision: Dict[str, Any]) -> None:
        self._human_decision = decision

    @workflow.query
    def get_status(self) -> Dict[str, Any]:
        return {
            "status": self._status,
            "extracted": self._extracted,
            "evaluation": self._evaluation,
            "human_decision": self._human_decision,
        }

    @workflow.run
    async def run(self, request_data: Dict[str, Any]) -> Dict[str, Any]:
        llm_retry_policy = RetryPolicy(
            initial_interval=timedelta(seconds=2),
            backoff_coefficient=2.0,
            maximum_interval=timedelta(seconds=30),
            maximum_attempts=4,
        )

        self._status = "EXTRACTING_DOCUMENT"
        self._extracted = await workflow.execute_activity(
            extract_document_with_ai,
            request_data,
            start_to_close_timeout=timedelta(seconds=45),
            retry_policy=llm_retry_policy,
        )

        self._status = "EVALUATING_RULES"
        self._evaluation = await workflow.execute_activity(
            evaluate_underwriting_rules,
            {
                "extracted": self._extracted,
                "requested_loan_amount": request_data["requested_loan_amount"],
                "tenor_months": request_data["tenor_months"],
            },
            start_to_close_timeout=timedelta(seconds=15),
        )

        if self._evaluation["requires_human_review"]:
            self._status = "WAITING_HUMAN_REVIEW"
            try:
                await workflow.wait_condition(
                    lambda: self._human_decision is not None,
                    timeout=timedelta(hours=24),
                )
            except TimeoutError:
                self._status = "EXPIRED_NO_REVIEW"
                return self._build_final_result(request_data["application_no"], "EXPIRED")

            final_decision = (
                "APPROVED_BY_UNDERWRITER"
                if self._human_decision["approved"]
                else "REJECTED_BY_UNDERWRITER"
            )
            self._status = final_decision
            return self._build_final_result(request_data["application_no"], final_decision)

        final_decision = self._evaluation["recommendation"]
        self._status = final_decision
        return self._build_final_result(request_data["application_no"], final_decision)

    def _build_final_result(self, application_no: str, final_decision: str) -> Dict[str, Any]:
        return {
            "application_no": application_no,
            "final_decision": final_decision,
            "extracted": self._extracted,
            "evaluation": self._evaluation,
            "human_decision": self._human_decision,
        }
