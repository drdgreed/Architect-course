# PP-2 container. Headless: no terminal, no prompts. Approvals arrive over HTTP.
# Base image tag is pinned. Update it on purpose, then re-run the acceptance tests.
FROM python:3.12.8-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

# Non-root user with no login shell. The UID is fixed so compose can match it.
RUN useradd --uid 10001 --create-home --shell /usr/sbin/nologin agent \
    && mkdir /data && chown 10001:10001 /data

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app ./app
COPY data ./data

USER 10001:10001

# No secrets here. ANTHROPIC_API_KEY and COC_APPROVER_TOKEN come from the environment at run time.
# Turn and spend caps default in code and are set by COC_MAX_TURNS, COC_MAX_BUDGET_USD and
# COC_PROCESS_BUDGET_USD (see compose.yaml).
ENV COC_MEMORY_DB=/data/memory.sqlite \
    COC_DOCS_DIR=/app/data/policies \
    COC_PORT=8000

EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
  CMD ["python", "-m", "app.main", "health"]
CMD ["python", "-m", "app.main", "serve"]
