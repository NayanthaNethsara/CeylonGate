FROM python:3.12-slim

COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

WORKDIR /app

COPY pyproject.toml uv.lock ./
COPY packages/core ./packages/core
COPY services/gov-mcp-gateway/pyproject.toml ./services/gov-mcp-gateway/pyproject.toml
COPY services/agents-gov/pyproject.toml ./services/agents-gov/pyproject.toml
COPY services/agent-b2b/pyproject.toml ./services/agent-b2b/pyproject.toml
COPY services/gov-mcp-gateway ./services/gov-mcp-gateway

RUN uv sync --frozen --package gov-mcp-gateway --no-dev

EXPOSE 8000

CMD ["uv", "run", "--no-sync", "uvicorn", "gov_mcp_gateway.main:app", "--host", "0.0.0.0", "--port", "8000"]
