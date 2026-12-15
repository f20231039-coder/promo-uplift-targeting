"""Start the hosted agent API: fetch the small agent database from private storage, then serve on port 7860.

Space secrets (set in the Space settings, never in code):
  GEMINI_API_KEY            the free Gemini key
  AWS_BEARER_TOKEN_BEDROCK  optional: paid backup when Gemini fails (capped per day)
  HF_TOKEN                  read token for the private dataset that holds agent.duckdb
Space variable:
  NUDGE_DB_REPO             that private dataset, e.g. "your-name/nudge-agent-db"
The database is downloaded, not stored in the Space, so visitors can only reach it through the guarded agent.
"""

from __future__ import annotations

import os
from pathlib import Path

import requests
import uvicorn


def fetch_db(dest: Path) -> None:
    if dest.exists() and dest.stat().st_size > 0:
        return
    repo, token = os.environ["NUDGE_DB_REPO"], os.environ["HF_TOKEN"]
    url = f"https://huggingface.co/datasets/{repo}/resolve/main/agent.duckdb"
    tmp = dest.with_suffix(".part")
    with requests.get(url, headers={"Authorization": f"Bearer {token}"}, stream=True, timeout=120) as r:
        r.raise_for_status()
        with open(tmp, "wb") as f:
            for chunk in r.iter_content(chunk_size=1 << 20):
                f.write(chunk)
    tmp.replace(dest)
    print(f"agent database ready: {dest.stat().st_size / 1e6:.1f} MB", flush=True)


if __name__ == "__main__":
    fetch_db(Path(os.environ["NUDGE_DB_PATH"]))
    uvicorn.run("nudge.sql_agent.api:app", host="0.0.0.0", port=7860)
