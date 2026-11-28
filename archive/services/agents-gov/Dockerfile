FROM python:3.12-slim

COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

WORKDIR /app

COPY pyproject.toml uv.lock ./
COPY packages/core ./packages/core
COPY services/gov-mcp-gateway/pyproject.toml ./services/gov-mcp-gateway/pyproject.toml
COPY services/agents-gov/pyproject.toml ./services/agents-gov/pyproject.toml
COPY services/agent-b2b/pyproject.toml ./services/agent-b2b/pyproject.toml
COPY services/agents-gov ./services/agents-gov

RUN uv sync --frozen --package agents-gov --no-dev

EXPOSE 8001

CMD ["uv", "run", "--no-sync", "uvicorn", "agents_gov.main:app", "--host", "0.0.0.0", "--port", "8001"]
