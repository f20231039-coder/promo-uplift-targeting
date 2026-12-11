import pytest

from nudge import config as nudge_config


@pytest.fixture
def tmp_warehouse(tmp_path, monkeypatch):
    """Point the configured DuckDB warehouse at a temporary file."""
    cfg = nudge_config.load_config()
    cfg["paths"]["warehouse"] = str(tmp_path / "test.duckdb")
    monkeypatch.setattr(nudge_config, "_override", cfg, raising=False)
    return tmp_path / "test.duckdb"
