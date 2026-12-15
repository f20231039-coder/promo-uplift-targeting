"""HTTP API for the Text-to-SQL agent.

Run: uv run uvicorn nudge.sql_agent.api:app --port 8000

Public mode (NUDGE_PUBLIC_MODE=1, for the hosted demo): visitors get "auto" only (free Gemini, with the paid Bedrock
model as a backup), each visitor may ask NUDGE_RATE_LIMIT_PER_HOUR questions an hour (default 10), and at most
NUDGE_BEDROCK_DAILY_CAP backup answers are paid for per day (default 100). Locally none of this applies.
"""

from __future__ import annotations

import logging
import os
import threading
import time
from collections import defaultdict, deque
from datetime import date
from typing import Literal

from fastapi import FastAPI, HTTPException, Request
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


def _public() -> bool:
    return os.environ.get("NUDGE_PUBLIC_MODE", "").strip().lower() in ("1", "true", "yes")


def _env_int(name: str, default: int) -> int:
    try:
        return int(os.environ.get(name, default))
    except ValueError:
        return default


_lock = threading.Lock()
_hits: dict[str, deque] = defaultdict(deque)  # visitor -> request times in the last hour
_backup_day = {"day": date.today(), "used": 0}


def reset_limits() -> None:
    with _lock:
        _hits.clear()
        _backup_day.update(day=date.today(), used=0)


def _allow_visitor(visitor: str) -> bool:
    limit, now = _env_int("NUDGE_RATE_LIMIT_PER_HOUR", 10), time.monotonic()
    with _lock:
        q = _hits[visitor]
        while q and now - q[0] > 3600:
            q.popleft()
        if len(q) >= limit:
            return False
        q.append(now)
        return True


def _take_backup_slot() -> bool:
    """Count one paid backup answer against today's cap; False once the cap is reached."""
    with _lock:
        if _backup_day["day"] != date.today():
            _backup_day.update(day=date.today(), used=0)
        if _backup_day["used"] >= _env_int("NUDGE_BEDROCK_DAILY_CAP", 100):
            return False
        _backup_day["used"] += 1
        return True


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "provider": choose_provider(), "providers": available_providers(), "public": _public()}


def _run(question: str, provider: str, max_retries: int = 6):
    llm = get_llm(provider, max_retries=max_retries)
    return ask(question, llm=llm), model_name(llm)


@app.post("/ask", response_model=AskResponse)
def ask_endpoint(req: AskRequest, request: Request) -> AskResponse:
    public = _public()
    if public:
        if req.model != "auto":
            raise HTTPException(status_code=400, detail="The online demo picks the model automatically.")
        # the web proxy forwards the visitor's address; direct callers fall back to their own
        visitor = request.headers.get("x-visitor-ip") or (request.client.host if request.client else "unknown")
        if not _allow_visitor(visitor):
            raise HTTPException(status_code=429, detail="That's the question limit for this hour. Try again later.")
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
            if not backups or (public and not _take_backup_slot()):
                raise
            log.warning("%s failed; falling back to %s", primary, backups[0], exc_info=True)
            primary, fallback = backups[0], True
            result, model = _run(req.question, primary)
    except Exception:  # noqa: BLE001 - never leak provider errors or keys to the page
        log.exception("agent failed")
        raise HTTPException(status_code=502, detail="The language model could not be reached. Try again.") from None
    return AskResponse(**result.to_dict(), model=model, provider=primary, fallback=fallback)
