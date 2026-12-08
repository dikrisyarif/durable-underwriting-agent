# Durable Underwriting AI Agent

![CI](https://github.com/dikrisyarif/durable-underwriting-agent/actions/workflows/ci.yml/badge.svg)

Production-grade AI credit underwriting orchestration service built with **Python**, **FastAPI**, **Temporal (Durable Execution)**, and **Google Gemini Structured Outputs**.

Designed to solve real-world financial AI reliability challenges: transient LLM API outages, schema hallucinations, PII log leakage, and human-in-the-loop (HITL) escalation for ambiguous credit applications.

## Architecture

~~~text
Client / LOS ──▶ FastAPI REST API ──▶ Temporal Workflow Engine
                                           │
                      ┌────────────────────┼────────────────────┐
                      ▼                    ▼                    ▼
           1. AI Extraction     2. Deterministic Rules   3. Human-in-the-Loop
          (Gemini Structured       (DTI & Confidence        (Temporal Signal
           Output + Retries)          Policy Check)          Pause / Resume)
~~~

## Key Engineering Highlights

- **Durable Execution & Automatic Retries:** LLM extraction runs inside a Temporal Activity with exponential backoff retries (`RetryPolicy`), recovering seamlessly from transient `503`/`429` provider errors without losing workflow state.
- **Strict Structured Outputs:** Uses Pydantic schemas (`ExtractedFinancialData`) enforced at the Gemini API layer to guarantee type-safe financial extraction and confidence scoring.
- **Human-in-the-Loop (HITL) Signals:** Applications with low AI extraction confidence (`< 0.85`), unverified employment, or borderline Debt-to-Income (`35%–50%`) automatically suspend (`WAITING_HUMAN_REVIEW`) and resume deterministically upon receiving an underwriter `@workflow.signal`.
- **PII Redaction Guardrails:** Masks Indonesian National IDs (`NIK`), phone numbers, emails, and bank account numbers before writing application logs.
- **Time-Skipping Workflow Tests:** Automated `pytest` suite verifies PII guardrails, underwriting policy rules, and end-to-end Temporal signal workflows in CI.

## API Endpoints

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/health` | Service health check |
| `POST` | `/api/underwriting/start` | Start a durable underwriting workflow |
| `GET` | `/api/underwriting/{workflow_id}/status` | Query live workflow state, extracted data, and flags |
| `POST` | `/api/underwriting/{workflow_id}/review` | Send a Human-in-the-Loop approval/rejection signal |

## Local Setup

1. **Install dependencies & configure environment:**
   ~~~bash
   python -m venv .venv
   # Windows PowerShell: .\.venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   cp .env.example .env
   ~~~
2. **Start Temporal local dev server (Terminal 1):**
   ~~~bash
   temporal server start-dev
   ~~~
3. **Start Temporal Worker (Terminal 2):**
   ~~~bash
   python worker.py
   ~~~
4. **Start FastAPI Server (Terminal 3):**
   ~~~bash
   uvicorn app.main:app --reload
   ~~~
5. **Run Automated Tests:**
   ~~~bash
   pytest -v
   ~~~
