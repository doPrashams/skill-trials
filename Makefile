.PHONY: up bootstrap image pilot aa main release2 strong fair cleanup review breakdown ui test down

up:
	docker compose -f infra/docker-compose.yml up -d

bootstrap:
	uv run python scripts/bootstrap.py

image:
	docker build -t skill-trials-sandbox -f infra/sandbox.Dockerfile infra

pilot:
	uv run python -m trials pilot --version v2 --runs 1 --concurrency 1 --max-tool-calls 12

fair:
	bash scripts/run_queue.sh experiments/fair_gpt41.yaml experiments/fair_mini.yaml

cleanup:
	bash scripts/run_queue.sh experiments/cleanup.yaml

review:
	uv run python -m trials review experiments/main.yaml

breakdown:
	uv run python scripts/failure_breakdown.py migrate_skill_version

ui:
	uv run python -m trials ui --port 8500

test:
	uv run ruff check trials tests --select E,F --ignore E501
	uv run pytest -q -m "not integration"

down:
	docker compose -f infra/docker-compose.yml down
