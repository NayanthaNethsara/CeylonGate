.PHONY: sync infra-up infra-down migrate migration seed scenario verify-audit tokens internal-keys dev-sandboxes dev-gateway dev-sovereign dev-portal dev-hotel-agent dev-ride-agent dev-ceylongate dev-cinnamon dev-uber health test format lint build-web clean clean-build up up-gov rebuild logs down

sync:
	uv sync --all-packages
	pnpm --dir apps/ceylongate install
	pnpm --dir apps/cinnamon-concierge install
	pnpm --dir apps/uber-rides install

infra-up:
	docker compose up -d postgres-gov redis

infra-down:
	docker compose stop postgres-gov redis

migrate:
	uv run python -m cg_common.migrations cg_sandboxes cg_gateway cg_sovereign cg_portal

migration:
	@test -n "$(pkg)" -a -n "$(m)" || (echo 'usage: make migration pkg=cg_gateway m="add partner tier"' && exit 1)
	uv run python -c 'import sys; from cg_common.migrations import new_revision; new_revision(sys.argv[1], sys.argv[2])' "$(pkg)" "$(m)"

seed:
	uv run python -m scripts.seed --reset

scenario:
	uv run python -m scripts.run_scenario

verify-audit:
	uv run python -m scripts.verify_audit

tokens:
	uv run python -m scripts.dev_tokens

internal-keys:
	@uv run python -m scripts.internal_keys

dev-sandboxes:
	uv run uvicorn cg_sandboxes.main:app --reload --port 8010

dev-gateway:
	uv run uvicorn cg_gateway.main:app --reload --port 8000

dev-sovereign:
	uv run uvicorn cg_sovereign.main:app --reload --port 8020

dev-portal:
	uv run uvicorn cg_portal.main:app --reload --port 8030

dev-hotel-agent:
	uv run uvicorn cg_hotel.main:app --reload --port 8100

dev-ride-agent:
	uv run uvicorn cg_ride.main:app --reload --port 8200

dev-ceylongate:
	pnpm --dir apps/ceylongate dev

dev-cinnamon:
	pnpm --dir apps/cinnamon-concierge dev

dev-uber:
	pnpm --dir apps/uber-rides dev

health:
	@for port in 8010 8000 8020 8030; do printf "%s " $$port; curl -s http://localhost:$$port/readyz || printf "not reachable"; echo ""; done
	@printf "8100 "; curl -s http://localhost:8100/healthz || printf "not reachable"; echo ""
	@printf "8200 "; curl -s http://localhost:8200/healthz || printf "not reachable"; echo ""

test:
	uv run pytest

format:
	uv run ruff check --fix packages services tests scripts
	uv run ruff format packages services tests scripts
	pnpm --dir apps/ceylongate format
	pnpm --dir apps/cinnamon-concierge format
	pnpm --dir apps/uber-rides format

lint:
	uv run ruff check packages services tests scripts
	uv run ruff format --check packages services tests scripts
	pnpm --dir apps/ceylongate lint
	pnpm --dir apps/ceylongate format:check
	pnpm --dir apps/cinnamon-concierge lint
	pnpm --dir apps/cinnamon-concierge format:check
	pnpm --dir apps/uber-rides lint
	pnpm --dir apps/uber-rides format:check

build-web:
	pnpm --dir apps/ceylongate build
	pnpm --dir apps/cinnamon-concierge build
	pnpm --dir apps/uber-rides build

up:
	docker compose up --build --remove-orphans

up-gov:
	docker compose up --build --remove-orphans postgres-gov redis sandboxes gateway sovereign-agent gov-portal-api ceylongate

rebuild:
	docker compose up -d --build $(s)

logs:
	docker compose logs -f $(s)

down:
	docker compose down --remove-orphans

clean-build:
	docker compose down -v --remove-orphans
	docker compose up --build -d --remove-orphans

clean:
	find . -name ".DS_Store" -delete && rm -rf .pytest_cache .ruff_cache
