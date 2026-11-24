FROM python:3.12-slim

COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

WORKDIR /app

COPY pyproject.toml uv.lock ./
COPY packages/core ./packages/core
COPY services/gov-mcp-gateway/pyproject.toml ./services/gov-mcp-gateway/pyproject.toml
COPY services/agents-gov/pyproject.toml ./services/agents-gov/pyproject.toml
COPY services/agent-b2b/pyproject.toml ./services/agent-b2b/pyproject.toml
COPY services/agent-b2b ./services/agent-b2b

RUN uv sync --frozen --package agent-b2b --no-dev

EXPOSE 8002

CMD ["uv", "run", "--no-sync", "uvicorn", "agent_b2b.main:app", "--host", "0.0.0.0", "--port", "8002"]
