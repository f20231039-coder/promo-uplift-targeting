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

ask:  ## agent API on :8000 + web page on http://localhost:3000/ask (needs GEMINI_API_KEY in .env, or Ollama)
	uv run uvicorn nudge.sql_agent.api:app --port 8000 & npm run dev --prefix app/web

sqleval:  ## 50 questions + 15 attacks -> analysis/reports/sqlagent_eval_<provider>.md
	uv run python -W ignore -m nudge.sql_agent.eval.run_eval
