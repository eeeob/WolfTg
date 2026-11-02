# The one place the development commands are written down: CI, pre-commit and
# CONTRIBUTING.md call these recipes, so they cannot drift apart.
#
# `uv` owns the environment: `uv run` creates `.venv` from `uv.lock` when it is missing or
# out of date, so no recipe needs a setup step first.

UV := uv
RUN := $(UV) run --locked --all-extras

# The two ends of the supported range; keep in sync with `requires-python` and the
# classifiers in `pyproject.toml`.
PYTHON_FLOOR := 3.10
PYTHON_CEIL := 3.14

.PHONY: help sync sync-minimal hooks format lint typecheck test test-minimal test-floor test-ceil check regen build version clean

help:
	@echo "Targets:"
	@echo "  sync          Install the dev environment with every extra from uv.lock"
	@echo "  sync-minimal  Install the dev environment without extras (async only)"
	@echo "  hooks         Install the pre-commit hooks (ruff and ty before each commit)"
	@echo "  format        Format with ruff and apply its safe fixes"
	@echo "  lint          ruff check and ruff format --check"
	@echo "  typecheck     ty check"
	@echo "  test          Run the test suite with every extra"
	@echo "  test-minimal  Run the test suite without extras (sync tests needing requests skip)"
	@echo "  test-floor    Run the tests on Python $(PYTHON_FLOOR) with the lowest allowed versions"
	@echo "  test-ceil     Run the tests on Python $(PYTHON_CEIL) with the newest versions"
	@echo "  check         lint, typecheck and test"
	@echo "  regen         Regenerate methods/types/enums/errors offline from compiler/*/source.json"
	@echo "  build         Build the sdist and wheel into dist/"
	@echo "  version       Print the version hatch reads from WolfTg/__init__.py"
	@echo "  clean         Remove build artefacts and tool caches"

# Only needed for an editor or a REPL: every other recipe syncs on its own.
sync:
	$(UV) sync --all-extras

sync-minimal:
	$(UV) sync

# Once per clone; safe to repeat.
hooks:
	$(RUN) pre-commit install

format:
	$(RUN) ruff format .
	$(RUN) ruff check --fix .

lint:
	$(RUN) ruff check .
	$(RUN) ruff format --check .

# Target version and platform are fixed in `[tool.ty.environment]`.
typecheck:
	$(RUN) ty check

test:
	$(RUN) python -m pytest -q

# The promise of `pip install WolfTg`: the package imports without any extra, and every test
# that needs `requests` skips instead of failing.
test-minimal:
	$(UV) run --locked --isolated --no-dev --group test python -c "import WolfTg"
	$(UV) run --locked --isolated --no-dev --group test python -m pytest -q

# Both ends of every dependency range. Throwaway environments resolved from pyproject.toml,
# never from uv.lock, which they leave untouched (CI runs `uv lock --upgrade` for the ceil).
test-floor:
	$(UV) run --python $(PYTHON_FLOOR) --isolated --resolution lowest-direct --all-extras --group test python -m pytest -q

test-ceil:
	$(UV) run --python $(PYTHON_CEIL) --isolated --upgrade --all-extras --group test python -m pytest -q

check: lint typecheck test

# Offline generators only; `compiler/compiler.py` fetches the schema from the live API first.
regen:
	$(UV) run --locked python compiler/schema/compiler.py
	$(UV) run --locked python compiler/errors/compiler.py

build:
	$(UV) build

version:
	@$(UV) run --no-project --with hatchling hatchling version

clean:
	rm -rf dist build .pytest_cache .ruff_cache
