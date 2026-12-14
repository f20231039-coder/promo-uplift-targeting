"""LLM provider switch.

Provider is chosen by NUDGE_LLM_PROVIDER, or automatically: gemini if GEMINI_API_KEY is set, else local ollama.
  gemini            - Google Gemini free-tier API via its OpenAI-compatible endpoint (GEMINI_API_KEY, NUDGE_LLM_MODEL)
  ollama            - local model, nothing leaves the machine (NUDGE_LLM_MODEL, default DEFAULT_OLLAMA_MODEL)
  bedrock           - Amazon Bedrock API key via its OpenAI-compatible (Mantle) endpoint
                      (AWS_BEARER_TOKEN_BEDROCK, AWS_REGION default us-east-1, model default Qwen3-Coder-480B).
                      PAID per token (billed to the AWS account / its credits) - optional, for comparison only.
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
DEFAULT_BEDROCK_MODEL = "qwen.qwen3-coder-480b-a35b-instruct"  # Claude needs Anthropic access on the account
BEDROCK_BASE_URL = "https://bedrock-mantle.{region}.api.aws/v1"  # Bedrock's OpenAI-compatible endpoint
DEFAULT_BEDROCK_REGION = "us-east-1"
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


def choose_provider() -> str:
    """NUDGE_LLM_PROVIDER if set; else gemini (free) if its key exists, else bedrock if its key exists, else ollama."""
    _load_dotenv()
    explicit = os.environ.get("NUDGE_LLM_PROVIDER", "").lower()
    if explicit:
        return explicit
    if os.environ.get("GEMINI_API_KEY"):
        return "gemini"
    if os.environ.get("AWS_BEARER_TOKEN_BEDROCK"):
        return "bedrock"
    return "ollama"


PROVIDER_KEYS = {"gemini": "GEMINI_API_KEY", "bedrock": "AWS_BEARER_TOKEN_BEDROCK"}  # hosted models the page offers


def available_providers() -> list[str]:
    """Hosted providers whose key is set, in preference order (free Gemini first)."""
    _load_dotenv()
    return [p for p, key in PROVIDER_KEYS.items() if os.environ.get(key)]


def get_llm(provider: str | None = None, max_retries: int = 6):
    """Chat model for `provider` (default: choose_provider()). NUDGE_LLM_MODEL only overrides the default provider."""
    override = None if provider else os.environ.get("NUDGE_LLM_MODEL")
    provider = provider or choose_provider()
    _load_dotenv()
    if provider == "ollama":
        from langchain_ollama import ChatOllama

        return ChatOllama(
            model=override or DEFAULT_OLLAMA_MODEL,
            temperature=0,
            reasoning=False,  # no hidden chain-of-thought: faster, and the SQL is what we show
            num_ctx=8192,
            keep_alive="30m",
        )
    if provider in ("gemini", "bedrock", "openai_compatible"):
        from langchain_openai import ChatOpenAI

        if provider == "gemini":
            model, base_url, key = DEFAULT_GEMINI_MODEL, GEMINI_BASE_URL, "GEMINI_API_KEY"
        elif provider == "bedrock":
            region = os.environ.get("AWS_REGION") or DEFAULT_BEDROCK_REGION
            base_url = BEDROCK_BASE_URL.format(region=region)
            model, key = DEFAULT_BEDROCK_MODEL, "AWS_BEARER_TOKEN_BEDROCK"
        else:
            model, base_url, key = "", os.environ["NUDGE_LLM_BASE_URL"], "NUDGE_LLM_API_KEY"
        return ChatOpenAI(
            model=override or model,
            base_url=base_url,
            api_key=os.environ[key],
            temperature=0,
            max_retries=max_retries,  # free tiers rate-limit (HTTP 429); back off and retry
            timeout=60,
        )
    raise ValueError(f"unknown NUDGE_LLM_PROVIDER: {provider}")


def model_name(llm) -> str:
    for attr in ("model_id", "model", "model_name"):
        if isinstance(getattr(llm, attr, None), str):
            return getattr(llm, attr)
    return type(llm).__name__
