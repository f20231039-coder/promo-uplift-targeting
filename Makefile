# Every target is a thin wrapper over a command you can also run by hand from the repo root.
DBT = uv run dbt --no-use-colors
DBT_DIRS = --project-dir nudge_dbt --profiles-dir nudge_dbt

.PHONY: setup data build analyze export test lint ask sqleval

setup:
	uv sync --all-groups
	uv run python -c "import pathlib; pathlib.Path('data/raw').mkdir(parents=True, exist_ok=True)"

data:
	uv run python -m nudge.load

build:
	$(DBT) build $(DBT_DIRS)

analyze:
	uv run python -m nudge.pipeline all

export:
	uv run python -m nudge.export

test:
	uv run pytest -m "not data"
	$(DBT) test $(DBT_DIRS)

lint:
	uv run ruff check src tests
	uv run sqlfluff lint nudge_dbt/models

ask:
	@echo "Defined in Stage 6 (Task 22)"

sqleval:
	@echo "Defined in Stage 6 (Task 21)"
