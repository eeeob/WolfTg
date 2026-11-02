# Contributing to WolfTg

[العربية](CONTRIBUTING.ar.md)

Thanks for helping improve WolfTg. This guide covers the local setup, the checks a pull request
must pass, and the rules specific to this repository.

## Setup

WolfTg uses [uv](https://docs.astral.sh/uv/). Python 3.10 or newer is required.

```bash
uv sync                             # or: make sync
uv run --locked pre-commit install  # or: make hooks (ruff and ty before each commit)
```

`uv sync` installs the package in editable mode with the `dev` dependency group (`test` +
`lint`). Only an editor or a REPL needs this step; every other `make` target syncs on its own.

## Checks before a pull request

CI runs all of these and blocks on any failure. Each `make` target has its raw `uv` command
next to it, for systems without `make`.

| Check | `make` | Raw command |
|---|---|---|
| Lint | `make lint` | `uv run --locked ruff check .` and `uv run --locked ruff format --check .` |
| Auto-fix | `make format` | `uv run --locked ruff format .` and `uv run --locked ruff check --fix .` |
| Types | `make typecheck` | `uv run --locked ty check` |
| Tests | `make test` | `uv run --locked python -m pytest -q` |
| All of the above | `make check` | |
| Lowest dependencies | `make test-floor` | `uv run --python 3.10 --isolated --resolution lowest-direct --group test python -m pytest -q` |
| Newest dependencies | `make test-ceil` | `uv run --python 3.14 --isolated --upgrade --group test python -m pytest -q` |

`ruff` and `ty` must report zero diagnostics.

## Generated code

These files are generated from the WolfTg API and must never be edited by hand:

- `WolfTg/methods/`, `WolfTg/types/`, `WolfTg/enums/` (except `base.py`)
- `WolfTg/errors/exceptions/`

They start with `# This file is auto-generated`. To change them, change the generator in
`compiler/` and regenerate:

```bash
uv run python compiler/compiler.py           # fetch the live API schema and errors, then generate
uv run python compiler/schema/compiler.py    # offline, from compiler/schema/source.json
uv run python compiler/errors/compiler.py    # offline, from compiler/errors/source.json
```

`make regen` runs the two offline generators. `compiler/*/source.json` is fetched from the API;
do not edit it by hand. Commit the generator change and the regenerated files together.

## Tests

- `tests/` mirrors the library in folders (`client/`, `session/`, `errors/`, `methods/`,
  `models/`, `enums/`, `typings/`, `compiler/`, `package/`). There is no `__init__.py`: pytest
  runs with `--import-mode=importlib`, so test file names may repeat across folders.
- The fake session and canned bodies (`FakeSession`, `OK_BODY`, `ERR_BODY`,
  `rate_limited_body`) live in `tests/support.py`; import them with `from support import ...`.
  The `session_factory` fixture is in `tests/conftest.py`. Tests never hit the network.
- Never put a real API key in tests or code. Use `"K"`.

## Code rules

- Logging: `logging.getLogger(__name__)`, `%`-style arguments, English messages, no handlers.
- Never log or put request data, passwords, verification codes, or headers in log or
  exception messages.
- The retry loop lives in one place, `Session.__call__` in `WolfTg/session/session.py`. A
  transport (such as `AiohttpSession`) subclasses `Session` and implements `make_request`.
- Import external names (`pytrove`, the standard library) from their own library; WolfTg does
  not re-export them.
- Code must run on Python 3.10 (`ruff` targets `py310`).

## Changelog

Add a short, user-facing entry under `## [Unreleased]` in [CHANGELOG.md](CHANGELOG.md) for every
change users can notice. Mark breaking changes with **Breaking:**.

## Releasing

1. Bump `__version__` in `WolfTg/__init__.py` (Semantic Versioning). `make version`
   (`uv run --no-project --with hatchling hatchling version`) prints the version the build
   will use.
2. In [CHANGELOG.md](CHANGELOG.md), move the `Unreleased` entries under a new
   `## [X.Y.Z] - YYYY-MM-DD` section and update the links at the bottom.
3. Commit, then push a tag `vX.Y.Z`. CI builds the package with `uv build`, publishes it to PyPI
   (trusted publishing) and creates the GitHub release, which links to `CHANGELOG.md` at that
   tag.
