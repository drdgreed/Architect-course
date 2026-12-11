# PP-3 headless runner. Build from the project root, with your coc_platform/ package beside this file.
# Base image tag is pinned; re-check it when you rebuild (UNVERIFIED here: no registry access in this stage).
FROM python:3.12.8-slim-bookworm

# Non-root user with a fixed UID so compose.yaml can match it. No login shell.
RUN useradd --uid 10001 --create-home --shell /usr/sbin/nologin agent
WORKDIR /app

# The data volume mounts here. Create it owned by the agent user so a new named volume is writable under read_only.
RUN mkdir -p /var/lib/coc && chown 10001:10001 /var/lib/coc

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY coc_platform ./coc_platform
COPY eval/world.json ./eval/world.json

USER 10001:10001

# No secrets here. The API key arrives at run time through the environment only.
HEALTHCHECK --interval=30s --timeout=5s --retries=3 CMD ["python", "-c", "import coc_platform.wiring as w; w.load_world()"]

CMD ["python", "-m", "coc_platform.main"]
