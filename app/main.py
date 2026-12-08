import os
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from temporalio.client import Client

from app.models.schemas import HumanReviewSignal, UnderwritingRequest
from app.workflows.underwriting_workflow import UnderwritingWorkflow

load_dotenv()

app = FastAPI(
    title="Durable Underwriting AI Agent",
    description="AI-powered credit underwriting orchestrated with Temporal Durable Execution & Human-in-the-Loop signals.",
    version="1.0.0",
)

TEMPORAL_HOST = os.getenv("TEMPORAL_HOST", "localhost:7233")
TASK_QUEUE = os.getenv("TEMPORAL_TASK_QUEUE", "underwriting-agent-queue")


async def get_temporal_client() -> Client:
    return await Client.connect(TEMPORAL_HOST)


@app.get("/health")
async def health_check():
    return {"status": "ok", "service": "durable-underwriting-agent"}


@app.post("/api/underwriting/start")
async def start_underwriting(req: UnderwritingRequest):
    client = await get_temporal_client()
    workflow_id = f"underwriting-{req.application_no}"

    handle = await client.start_workflow(
        UnderwritingWorkflow.run,
        req.model_dump(),
        id=workflow_id,
        task_queue=TASK_QUEUE,
    )
    return {
        "workflow_id": handle.id,
        "run_id": handle.first_execution_run_id,
        "message": "Underwriting workflow started.",
    }


@app.get("/api/underwriting/{workflow_id}/status")
async def get_underwriting_status(workflow_id: str):
    client = await get_temporal_client()
    handle = client.get_workflow_handle(workflow_id)
    try:
        state = await handle.query(UnderwritingWorkflow.get_status)
        return {"workflow_id": workflow_id, **state}
    except Exception as exc:
        raise HTTPException(status_code=404, detail=f"Workflow not found or unavailable: {exc}")


@app.post("/api/underwriting/{workflow_id}/review")
async def submit_human_review(workflow_id: str, review: HumanReviewSignal):
    client = await get_temporal_client()
    handle = client.get_workflow_handle(workflow_id)
    try:
        await handle.signal(UnderwritingWorkflow.submit_human_review, review.model_dump())
        return {
            "workflow_id": workflow_id,
            "message": "Human review signal sent to durable workflow.",
        }
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Failed to send signal: {exc}")
