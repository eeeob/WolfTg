.POSIX:
.PHONY: help install lint format typecheck test test-floor test-ceil check regen build clean

help:
	@echo "Targets:"
	@echo "  install     Sync the dev environment from uv.lock"
	@echo "  lint        Run ruff check and ruff format --check"
	@echo "  format      Format with ruff and apply ruff fixes"
	@echo "  typecheck   Run ty check"
	@echo "  test        Run the test suite against uv.lock"
	@echo "  test-floor  Run tests on Python 3.10 with the lowest direct dependencies"
	@echo "  test-ceil   Run tests on Python 3.14 with the newest dependencies (uv.lock untouched)"
	@echo "  check       Run lint, typecheck and test"
	@echo "  regen       Regenerate code offline from compiler/*/source.json"
	@echo "  build       Build sdist and wheel into dist/"
	@echo "  clean       Remove build artefacts and tool caches"

install:
	uv sync

lint:
	uv run --locked ruff check .
	uv run --locked ruff format --check .

format:
	uv run ruff format .
	uv run ruff check --fix .

typecheck:
	uv run --locked ty check

test:
	uv run --locked python -m pytest -q

test-floor:
	uv run --python 3.10 --isolated --resolution lowest-direct --group test python -m pytest -q

# Resolves the newest allowed versions in a throwaway env without rewriting uv.lock (CI runs `uv lock --upgrade` instead).
test-ceil:
	uv run --python 3.14 --isolated --upgrade --group test python -m pytest -q

check: lint typecheck test

# Offline generators only; compiler/compiler.py fetches from the API.
regen:
	uv run python compiler/schema/compiler.py
	uv run python compiler/errors/compiler.py

build:
	uv build

clean:
	rm -rf dist build .pytest_cache .ruff_cache .mypy_cache
