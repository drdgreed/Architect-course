# PP-1 COC Knowledge Assistant. Build context is this folder.
# APP_DIR is the folder that holds the coc_assistant/ package. The default "." is your own build.
# The instructor solution is held back in the learner edition.
# The tag matches PP-2 and PP-3. UNVERIFIED: that this patch tag still exists on Docker Hub and what its digest is
# (smoke test A7). Before a real deploy, check the tag, then pin by digest: FROM python:3.12.8-slim-bookworm@sha256:<digest>.
FROM python:3.12.8-slim-bookworm

ARG APP_DIR=.
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PORT=8000 \
    CORPUS_DIR=/app/data/corpus INDEX_PATH=/app/.index/index.json

RUN useradd --system --uid 10001 --home-dir /app --shell /usr/sbin/nologin coc
WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY ${APP_DIR}/coc_assistant ./coc_assistant
COPY data ./data
COPY eval ./eval
# The code stays owned by root, so the runtime user cannot rewrite it in a plain `docker run`. Only the index
# folder is writable by the app user.
RUN mkdir -p /app/.index && chown coc:coc /app/.index

# The API key is not set here. It is supplied at run time (compose.yaml or docker run -e).
USER coc
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=3s --start-period=20s --retries=3 \
  CMD python -c "import os,urllib.request; urllib.request.urlopen('http://127.0.0.1:%s/health' % os.environ.get('PORT','8000'), timeout=2)"

CMD ["sh", "-c", "exec uvicorn coc_assistant.app:create_default_app --factory --host 0.0.0.0 --port ${PORT}"]
