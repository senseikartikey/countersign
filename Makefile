COMPOSE = docker compose -f infra/compose.yml --env-file infra/.env

.PHONY: up down ps logs
infra/.env:
	cp infra/.env.example infra/.env
up: infra/.env
	$(COMPOSE) up -d --wait
down:
	$(COMPOSE) down
ps:
	$(COMPOSE) ps -a
logs:
	$(COMPOSE) logs --tail=100

.PHONY: setup runner test lint gates
setup:
	uv sync
runner:
	docker build -q -t countersign-runner runner
test: runner
	.venv/bin/pytest -q
lint:
	.venv/bin/ruff check .
	.venv/bin/ruff format --check src tests
# The main table: the same repairs through three gates, on seeds that were not used while building.
gates: runner
	.venv/bin/python -m countersign.bench.gates --workers 4 --seeds 101 102 103 104 105 106 107 108
