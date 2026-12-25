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

.PHONY: setup runner test lint
setup:
	uv sync
runner:
	docker build -q -t countersign-runner runner
test: runner
	.venv/bin/pytest -q
lint:
	.venv/bin/ruff check .
	.venv/bin/ruff format --check src tests
