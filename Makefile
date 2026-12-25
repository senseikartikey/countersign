COMPOSE = docker compose -f infra/compose.yml --env-file infra/.env

.PHONY: up up-full down ps logs
infra/.env:
	cp infra/.env.example infra/.env
up up-full: infra/.env
	$(COMPOSE) $(if $(filter up-full,$@),--profile full) up -d --wait
down:
	$(COMPOSE) --profile full down
ps:
	$(COMPOSE) ps -a
logs:
	$(COMPOSE) logs --tail=100

# Everything a person can see. `make up` first; Ctrl-C stops what this started. The console is at http://localhost:3100/console
.PHONY: start demo site console-test
start:
	./infra/start.sh
# Break the pipeline and let the detector report it, while `make start` is running. FAULT=<name> picks another fault.
demo:
	.venv/bin/python -m countersign.bench.demo load $(or $(FAULT),acuity_codes_reversed)
	.venv/bin/python -m countersign.detector.report
# The public site, as plain files in console/out.
site:
	cd console && npm ci && npm run build
console-test:
	cd console && npm ci && npm run typecheck && npm test && npm run build && npm run build:console

.PHONY: setup runner test lint gates control chaos stream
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
	.venv/bin/python -m countersign.bench.gates --workers 4 --seeds 201 202 203 204 205 206 207 208
# The Java control plane, with its tests.
control:
	cd control-plane && mvn -q -B verify
	cd ingest && mvn -q -B verify
# Kills services at every dangerous moment. Needs `make up`, `make runner` and `make control`. No AI.
chaos:
	.venv/bin/python -m countersign.bench.chaos
# Sends the same hospital events four bad ways; the report must not change. Needs `make up-full`, `make runner` and `make control`. No AI.
stream:
	.venv/bin/python -m countersign.bench.stream
