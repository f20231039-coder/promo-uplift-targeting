"""LLM provider switch.

Provider is chosen by NUDGE_LLM_PROVIDER, or automatically: gemini if GEMINI_API_KEY is set, else local ollama.
  gemini            - Google Gemini free-tier API via its OpenAI-compatible endpoint (GEMINI_API_KEY, NUDGE_LLM_MODEL)
  ollama            - local model, nothing leaves the machine (NUDGE_LLM_MODEL, default DEFAULT_OLLAMA_MODEL)
  openai_compatible - any other OpenAI-style endpoint (NUDGE_LLM_BASE_URL, NUDGE_LLM_API_KEY, NUDGE_LLM_MODEL)
Keys may live in a git-ignored `.env` file at the repo root (KEY=value lines). Real environment variables win.
What is sent to a hosted model: the question, the table/column descriptions and up to 20 aggregated result rows.
client_id values never leave the database (guardrails block and mask them).
"""

from __future__ import annotations

import os

from nudge.config import repo_path

DEFAULT_OLLAMA_MODEL = "qwen3.5:9b"
DEFAULT_GEMINI_MODEL = "gemini-flash-lite-latest"  # fast on the free tier (Dec 2026); override with NUDGE_LLM_MODEL
GEMINI_BASE_URL = "https://generativelanguage.googleapis.com/v1beta/openai/"
ENV_FILE = repo_path(".env")


def _load_dotenv() -> None:
    if not ENV_FILE.exists():
        return
    for line in ENV_FILE.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def get_llm():
    _load_dotenv()
    provider = os.environ.get("NUDGE_LLM_PROVIDER", "").lower() or (
        "gemini" if os.environ.get("GEMINI_API_KEY") else "ollama"
    )
    if provider == "ollama":
        from langchain_ollama import ChatOllama

        return ChatOllama(
            model=os.environ.get("NUDGE_LLM_MODEL", DEFAULT_OLLAMA_MODEL),
            temperature=0,
            reasoning=False,  # no hidden chain-of-thought: faster, and the SQL is what we show
            num_ctx=8192,
            keep_alive="30m",
        )
    if provider in ("gemini", "openai_compatible"):
        from langchain_openai import ChatOpenAI

        gemini = provider == "gemini"
        return ChatOpenAI(
            model=os.environ.get("NUDGE_LLM_MODEL", DEFAULT_GEMINI_MODEL if gemini else ""),
            base_url=GEMINI_BASE_URL if gemini else os.environ["NUDGE_LLM_BASE_URL"],
            api_key=os.environ["GEMINI_API_KEY" if gemini else "NUDGE_LLM_API_KEY"],
            temperature=0,
            max_retries=6,  # free tiers rate-limit (HTTP 429); back off and retry
            timeout=60,
        )
    raise ValueError(f"unknown NUDGE_LLM_PROVIDER: {provider}")


def model_name(llm) -> str:
    return getattr(llm, "model", None) or getattr(llm, "model_name", None) or type(llm).__name__
