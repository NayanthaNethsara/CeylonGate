.PHONY: sync db-up db-down seed dev-gateway dev-agents-gov dev-agent-b2b dev-ceylongate dev-cinnamon dev-web health test format lint clean docker-up docker-down

sync:
	uv sync --all-packages
	pnpm --dir apps/ceylongate install
	pnpm --dir apps/cinnamon-concierge install
	pnpm --dir web install

db-up:
	docker compose up -d postgres-gov postgres-b2b

db-down:
	docker compose stop postgres-gov postgres-b2b

seed:
	uv run python -c "import asyncio; from gov_mcp_gateway.db.seed import run_seed; asyncio.run(run_seed())"

dev-gateway:
	uv run uvicorn gov_mcp_gateway.main:app --reload --port 8000

dev-agents-gov:
	uv run uvicorn agents_gov.main:app --reload --port 8001

dev-agent-b2b:
	uv run uvicorn agent_b2b.main:app --reload --port 8002

dev-ceylongate:
	pnpm --dir apps/ceylongate dev

dev-cinnamon:
	pnpm --dir apps/cinnamon-concierge dev

dev-web:
	pnpm --dir web dev

health:
	@curl -sf http://localhost:8000/health && echo ""
	@curl -sf http://localhost:8001/health && echo ""
	@curl -sf http://localhost:8002/health && echo ""
	@curl -sf http://localhost:3000/api/health && echo ""
	@curl -sf http://localhost:3001/api/health && echo ""

test:
	uv run pytest

format:
	uv run ruff check --fix packages services tests
	uv run ruff format packages services tests
	pnpm --dir apps/ceylongate format
	pnpm --dir apps/cinnamon-concierge format
	pnpm --dir web format

lint:
	uv run ruff check packages services tests
	uv run ruff format --check packages services tests
	pnpm --dir apps/ceylongate lint
	pnpm --dir apps/ceylongate format:check
	pnpm --dir apps/cinnamon-concierge lint
	pnpm --dir apps/cinnamon-concierge format:check

docker-up:
	docker compose up --build

docker-down:
	docker compose down

clean:
	find . -name ".DS_Store" -delete && rm -rf .pytest_cache .ruff_cache
