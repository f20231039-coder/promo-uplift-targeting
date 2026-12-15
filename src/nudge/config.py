"""Project configuration loaded from src/nudge/config.yaml."""

from __future__ import annotations

from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CONFIG = Path(__file__).with_name("config.yaml")

# Tests may set this to a modified config dict.
_override: dict | None = None


def load_config(path: str | Path = DEFAULT_CONFIG) -> dict:
    if _override is not None:
        return _override
    path = Path(path)
    if not path.is_absolute():
        path = REPO_ROOT / path
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f)


def repo_path(relative: str | Path) -> Path:
    """Resolve a config path relative to the repo root."""
    p = Path(relative)
    return p if p.is_absolute() else REPO_ROOT / p
