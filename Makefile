.PHONY: sync infra-up infra-down seed scenario verify-audit tokens dev-sandboxes dev-gateway dev-sovereign dev-portal dev-hotel-agent dev-ceylongate dev-cinnamon health test format lint clean up down

sync:
	uv sync --all-packages
	pnpm --dir apps/ceylongate install
	pnpm --dir apps/cinnamon-concierge install

infra-up:
	docker compose up -d postgres-gov postgres-b2b redis

infra-down:
	docker compose stop postgres-gov postgres-b2b redis

seed:
	uv run python -m scripts.seed --reset

scenario:
	uv run python -m scripts.run_scenario

verify-audit:
	uv run python -m scripts.verify_audit

tokens:
	uv run python -m scripts.dev_tokens

dev-sandboxes:
	OTEL_SERVICE_NAME=sandboxes uv run uvicorn cg_sandboxes.main:app --reload --port 8010

dev-gateway:
	OTEL_SERVICE_NAME=gateway uv run uvicorn cg_gateway.main:app --reload --port 8000

dev-sovereign:
	OTEL_SERVICE_NAME=sovereign-agent uv run uvicorn cg_sovereign.main:app --reload --port 8020

dev-portal:
	OTEL_SERVICE_NAME=gov-portal-api uv run uvicorn cg_portal.main:app --reload --port 8030

dev-hotel-agent:
	OTEL_SERVICE_NAME=hotel-agent uv run uvicorn cg_hotel.main:app --reload --port 8100

dev-ceylongate:
	pnpm --dir apps/ceylongate dev

dev-cinnamon:
	pnpm --dir apps/cinnamon-concierge dev

health:
	@curl -sf http://localhost:8010/healthz && echo ""
	@curl -sf http://localhost:8000/healthz && echo ""
	@curl -sf http://localhost:8020/healthz && echo ""
	@curl -sf http://localhost:8030/healthz && echo ""
	@curl -sf http://localhost:8100/healthz && echo ""

test:
	uv run pytest

format:
	uv run ruff check --fix packages services tests scripts
	uv run ruff format packages services tests scripts
	pnpm --dir apps/ceylongate format
	pnpm --dir apps/cinnamon-concierge format

lint:
	uv run ruff check packages services tests scripts
	uv run ruff format --check packages services tests scripts
	pnpm --dir apps/ceylongate lint
	pnpm --dir apps/ceylongate format:check
	pnpm --dir apps/cinnamon-concierge lint
	pnpm --dir apps/cinnamon-concierge format:check

up:
	docker compose up --build --remove-orphans

down:
	docker compose down --remove-orphans

clean:
	find . -name ".DS_Store" -delete && rm -rf .pytest_cache .ruff_cache
