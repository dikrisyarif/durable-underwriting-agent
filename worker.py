import asyncio
import logging
import os

from dotenv import load_dotenv
from temporalio.client import Client
from temporalio.worker import Worker

from app.activities.underwriting_activities import (
    evaluate_underwriting_rules,
    extract_document_with_ai,
)
from app.workflows.underwriting_workflow import UnderwritingWorkflow

load_dotenv()
logging.basicConfig(level=logging.INFO)


async def main() -> None:
    temporal_host = os.getenv("TEMPORAL_HOST", "localhost:7233")
    task_queue = os.getenv("TEMPORAL_TASK_QUEUE", "underwriting-agent-queue")

    client = await Client.connect(temporal_host)
    worker = Worker(
        client,
        task_queue=task_queue,
        workflows=[UnderwritingWorkflow],
        activities=[extract_document_with_ai, evaluate_underwriting_rules],
    )
    logging.info("Temporal Worker listening on queue: %s", task_queue)
    await worker.run()


if __name__ == "__main__":
    asyncio.run(main())
