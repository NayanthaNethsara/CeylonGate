FROM python:3.12-slim

COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

WORKDIR /app

COPY pyproject.toml uv.lock ./
COPY packages ./packages
COPY services ./services

RUN uv sync --frozen --package cg-hotel --no-dev

EXPOSE 8100

CMD ["uv", "run", "--no-sync", "uvicorn", "cg_hotel.main:app", "--host", "0.0.0.0", "--port", "8100"]
