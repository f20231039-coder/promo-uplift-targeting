"""The Text-to-SQL agent as a Vercel Python function, served at /api/agent/* (next.config.ts rewrites it here).

The agent code is copied into ../_agent during Vercel's install step (scripts/vendor-agent.mjs), so the function runs
exactly the code in src/nudge. On a cold start the agent database is downloaded from a private Hugging Face dataset
into /tmp: it is never in git or in the deployment, so visitors reach it only through the guarded agent.

Secrets (Vercel project settings, never in code): GEMINI_API_KEY, AWS_BEARER_TOKEN_BEDROCK (paid backup, optional),
HF_TOKEN (read-only access to the dataset). Public mode is on: Gemini first, a capped Bedrock backup, and a per-visitor
hourly limit. Vercel runs several short-lived copies, so those limits apply per copy.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

import requests
from fastapi import FastAPI

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "_agent" / "src"))
for key, value in {
    "NUDGE_PUBLIC_MODE": "1",
    "NUDGE_DB_PATH": "/tmp/agent.duckdb",
    "NUDGE_DB_REPO": "Aryan4676/promo-uplift-agent-db",
    "NUDGE_RATE_LIMIT_PER_HOUR": "10",
    "NUDGE_BEDROCK_DAILY_CAP": "20",
}.items():
    os.environ.setdefault(key, value)


def fetch_db(dest: Path) -> None:
    if dest.exists() and dest.stat().st_size > 0:
        return
    url = f"https://huggingface.co/datasets/{os.environ['NUDGE_DB_REPO']}/resolve/main/agent.duckdb"
    tmp = dest.with_suffix(".part")
    with requests.get(url, headers={"Authorization": f"Bearer {os.environ['HF_TOKEN']}"}, stream=True, timeout=60) as r:
        r.raise_for_status()
        with open(tmp, "wb") as f:
            for chunk in r.iter_content(chunk_size=1 << 20):
                f.write(chunk)
    tmp.replace(dest)


fetch_db(Path(os.environ["NUDGE_DB_PATH"]))

from nudge.sql_agent.api import app as agent  # noqa: E402

app = FastAPI(title="Ask the campaign data", docs_url=None, redoc_url=None, openapi_url=None)
app.mount("/api/agent", agent)
