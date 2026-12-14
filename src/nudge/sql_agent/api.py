"""HTTP API for the Text-to-SQL agent (local demo).

Run: uv run uvicorn nudge.sql_agent.api:app --port 8000
"""

from __future__ import annotations

import logging
from typing import Literal

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field, field_validator

from nudge.sql_agent.graph import ask
from nudge.sql_agent.llm import available_providers, choose_provider, get_llm, model_name

log = logging.getLogger(__name__)
app = FastAPI(title="Ask the campaign data", version="0.1.0")


class AskRequest(BaseModel):
    question: str = Field(min_length=1, max_length=1000)
    # auto = the default provider (free Gemini), falling back to Bedrock if it fails; or pin one provider
    model: Literal["auto", "gemini", "bedrock"] = "auto"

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
    model: str  # model id that answered
    provider: str
    fallback: bool  # True when auto mode switched to the backup provider


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "provider": choose_provider(), "providers": available_providers()}


def _run(question: str, provider: str, max_retries: int = 6):
    llm = get_llm(provider, max_retries=max_retries)
    return ask(question, llm=llm), model_name(llm)


@app.post("/ask", response_model=AskResponse)
def ask_endpoint(req: AskRequest) -> AskResponse:
    available = available_providers()
    if req.model != "auto" and req.model not in available:
        raise HTTPException(status_code=400, detail=f"{req.model} is not configured on this machine.")
    primary = req.model if req.model != "auto" else choose_provider()
    backups = [p for p in available if p != primary] if req.model == "auto" else []
    fallback = False
    try:
        try:
            # in auto mode with a backup, give up on the primary sooner so the fallback answers in time
            result, model = _run(req.question, primary, max_retries=2 if backups else 6)
        except Exception:  # noqa: BLE001
            if not backups:
                raise
            log.warning("%s failed; falling back to %s", primary, backups[0], exc_info=True)
            primary, fallback = backups[0], True
            result, model = _run(req.question, primary)
    except Exception:  # noqa: BLE001 - never leak provider errors or keys to the page
        log.exception("agent failed")
        raise HTTPException(status_code=502, detail="The language model could not be reached. Try again.") from None
    return AskResponse(**result.to_dict(), model=model, provider=primary, fallback=fallback)
