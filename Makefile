.PHONY: up down logs test lint fmt typecheck demo

up:        ## build + start the whole stack
	docker compose up -d --build

down:      ## stop and wipe volumes
	docker compose down -v

logs:      ## tail the saga participants
	docker compose logs -f api relay inventory payment projector

test:      ## run the test suite
	uv run pytest -q

lint:      ## ruff check + format check
	uv run ruff check . && uv run ruff format --check .

fmt:       ## autoformat + autofix
	uv run ruff format . && uv run ruff check --fix .

typecheck: ## mypy on the package
	uv run mypy src

demo:      ## drive a successful order through the saga
	./scripts/demo.sh
