"""HTTP API for the Text-to-SQL agent (local demo).

Run: uv run uvicorn nudge.sql_agent.api:app --port 8000
"""

from __future__ import annotations

import logging

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field, field_validator

from nudge.sql_agent.graph import ask
from nudge.sql_agent.llm import choose_provider

log = logging.getLogger(__name__)
app = FastAPI(title="Ask the campaign data", version="0.1.0")


class AskRequest(BaseModel):
    question: str = Field(min_length=1, max_length=1000)

    @field_validator("question")
    @classmethod
    def not_blank(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("question must not be blank")
        return v


class AskResponse(BaseModel):
    answer: str
    sql: str | None
    columns: list[str]
    rows: list[list]
    blocked: bool
    refused: bool
    reason: str | None
    retries: int
    latency_ms: int
    model: str


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "provider": choose_provider()}


@app.post("/ask", response_model=AskResponse)
def ask_endpoint(req: AskRequest) -> AskResponse:
    try:
        result = ask(req.question)
    except Exception:  # noqa: BLE001 - never leak provider errors or keys to the page
        log.exception("agent failed")
        raise HTTPException(status_code=502, detail="The language model could not be reached. Try again.") from None
    return AskResponse(**result.to_dict(), model=choose_provider())
