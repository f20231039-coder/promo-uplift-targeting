# Agent API for the hosted demo (Render free web service). Build context: the repo root.
FROM python:3.11-slim
WORKDIR /app

COPY app/deploy/agent-api/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# only the agent and what it reads: no data is in the image (the database is fetched privately at start-up)
COPY src/nudge ./src/nudge
COPY nudge_dbt/models/marts/_marts.yml ./nudge_dbt/models/marts/_marts.yml
COPY app/deploy/agent-api/start.py .

# Public mode: Gemini first, Bedrock only as a capped backup, per-visitor hourly limit (src/nudge/sql_agent/api.py).
ENV PYTHONPATH=/app/src \
    NUDGE_PUBLIC_MODE=1 \
    NUDGE_DB_PATH=/tmp/agent.duckdb \
    NUDGE_DB_REPO=Aryan4676/promo-uplift-agent-db \
    NUDGE_RATE_LIMIT_PER_HOUR=10 \
    NUDGE_BEDROCK_DAILY_CAP=100

CMD ["python", "start.py"]
