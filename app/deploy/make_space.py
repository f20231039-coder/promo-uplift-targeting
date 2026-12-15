"""Assemble the Hugging Face Space for the agent API into build/hf-space/ (git-ignored).

Run: uv run python app/deploy/make_space.py
Then push build/hf-space/ to the Space's git repo. Contains only the agent code, its config and the dbt column docs;
no data (the database is fetched from a private dataset at start-up, see app/deploy/hf-space/start.py).
"""

from __future__ import annotations

import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "build" / "hf-space"
FILES = [
    "src/nudge/__init__.py",
    "src/nudge/config.py",
    "src/nudge/config.yaml",
    "nudge_dbt/models/marts/_marts.yml",
]


def main() -> None:
    shutil.rmtree(OUT, ignore_errors=True)
    shutil.copytree(ROOT / "app" / "deploy" / "hf-space", OUT)
    for rel in FILES:
        (OUT / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / rel, OUT / rel)
    shutil.copytree(ROOT / "src/nudge/sql_agent", OUT / "src/nudge/sql_agent",
                    ignore=shutil.ignore_patterns("__pycache__", "eval"))
    files = sorted(p.relative_to(OUT).as_posix() for p in OUT.rglob("*") if p.is_file())
    print(f"{len(files)} files -> {OUT}")
    for f in files:
        print("  ", f)


if __name__ == "__main__":
    main()
