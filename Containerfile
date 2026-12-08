# Pipeline image: Python 3.12, uv-managed deps, runs as non-root. Multi-arch (arm64 ok).
FROM python:3.12.11-slim

COPY --from=ghcr.io/astral-sh/uv:0.7.21 /uv /usr/local/bin/uv

RUN useradd --create-home --uid 10001 app && mkdir /app /data && chown app /app /data
WORKDIR /app
USER app

ENV UV_LINK_MODE=copy \
    UV_PROJECT_ENVIRONMENT=/app/.venv \
    PATH=/app/.venv/bin:$PATH \
    PYTHONPATH=src \
    PYTHONUNBUFFERED=1

COPY --chown=app pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project

COPY --chown=app src/ src/
COPY --chown=app dbt/ dbt/
