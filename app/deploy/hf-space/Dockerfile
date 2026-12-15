# Agent API for the hosted demo (Hugging Face Spaces, free CPU). Built from the folder app/deploy/make_space.py assembles.
FROM python:3.11-slim

RUN useradd -m -u 1000 user
WORKDIR /home/user/app

COPY --chown=user requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY --chown=user . .
USER user

# Public mode: Gemini first, Bedrock only as a capped backup, per-visitor hourly limit (see src/nudge/sql_agent/api.py).
ENV PYTHONPATH=/home/user/app/src \
    NUDGE_PUBLIC_MODE=1 \
    NUDGE_DB_PATH=/home/user/agent.duckdb \
    NUDGE_RATE_LIMIT_PER_HOUR=10 \
    NUDGE_BEDROCK_DAILY_CAP=100

EXPOSE 7860
CMD ["python", "start.py"]
