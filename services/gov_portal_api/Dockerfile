FROM python:3.12-slim

COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

ENV UV_HTTP_TIMEOUT=120 \
    UV_HTTP_RETRIES=5 \
    UV_LINK_MODE=copy

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends espeak-ng && rm -rf /var/lib/apt/lists/*

COPY pyproject.toml uv.lock ./
COPY packages/cg_common/pyproject.toml packages/cg_common/pyproject.toml
COPY services/gateway/pyproject.toml services/gateway/pyproject.toml
COPY services/gov_portal_api/pyproject.toml services/gov_portal_api/pyproject.toml
COPY services/hotel_agent/pyproject.toml services/hotel_agent/pyproject.toml
COPY services/sandboxes/pyproject.toml services/sandboxes/pyproject.toml
COPY services/sovereign_agent/pyproject.toml services/sovereign_agent/pyproject.toml

RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --package cg-portal --no-dev --no-install-workspace

COPY packages ./packages
COPY services ./services

RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --package cg-portal --no-dev

EXPOSE 8030

CMD ["uv", "run", "--no-sync", "uvicorn", "cg_portal.main:app", "--host", "0.0.0.0", "--port", "8030"]
