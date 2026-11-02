# Contributing to WolfTg

[العربية](CONTRIBUTING.ar.md)

Thanks for helping improve WolfTg. This guide covers the local setup, the checks a pull request
must pass, and the rules specific to this repository.

## Setup

WolfTg uses [uv](https://docs.astral.sh/uv/). Python 3.10 or newer is required.

```bash
uv sync --all-extras                                # or: make sync
uv run --locked --all-extras pre-commit install     # or: make hooks (ruff and ty before each commit)
```

`uv sync --all-extras` installs the package in editable mode with every extra (`sync`, which
brings `requests`) and the `dev` dependency group (`test` + `lint`). `uv sync` (or
`make sync-minimal`) leaves the extras out, like `pip install WolfTg`: only the async client
works there. Only an editor or a REPL needs this step; every other `make` target syncs on its
own.

## Checks before a pull request

CI runs all of these and blocks on any failure. Each `make` target has its raw `uv` command
next to it, for systems without `make`.

| Check | `make` | Raw command |
|---|---|---|
| Lint | `make lint` | `uv run --locked --all-extras ruff check .` and `uv run --locked --all-extras ruff format --check .` |
| Auto-fix | `make format` | `uv run --locked --all-extras ruff format .` and `uv run --locked --all-extras ruff check --fix .` |
| Types | `make typecheck` | `uv run --locked --all-extras ty check` |
| Tests | `make test` | `uv run --locked --all-extras python -m pytest -q` |
| All of the above | `make check` | |
| Tests without extras | `make test-minimal` | `uv run --locked --isolated --no-dev --group test python -c "import WolfTg"` and `uv run --locked --isolated --no-dev --group test python -m pytest -q` |
| Lowest dependencies | `make test-floor` | `uv run --python 3.10 --isolated --resolution lowest-direct --all-extras --group test python -m pytest -q` |
| Newest dependencies | `make test-ceil` | `uv run --python 3.14 --isolated --upgrade --all-extras --group test python -m pytest -q` |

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

- `tests/` mirrors the library in folders (`client/`, `session/`, `synchronous/`,
  `asynchronous/`, `errors/`, `methods/`, `models/`, `enums/`, `typings/`, `compiler/`,
  `package/`). There is no `__init__.py`: pytest runs with `--import-mode=importlib`, so test
  file names may repeat across folders.
- The shared fakes and canned bodies (`FakeSession`, `FakeAsyncSession`, `OK_BODY`,
  `ERR_BODY`, `rate_limited_body`, `needs_sync`) live in `tests/support.py`; import them with
  `from support import ...`. The `sync_factory` and `async_factory` fixtures are in
  `tests/conftest.py`. Tests never hit the network.
- A test that needs `requests` (the `sync` extra) is marked `@needs_sync` or skips on its own,
  so `make test-minimal` passes without extras.
- Never put a real API key in tests or code. Use `"K"`.

## Code rules

- Logging: `logging.getLogger(__name__)`, `%`-style arguments, English messages, no handlers.
- Never log or put request data, passwords, verification codes, or headers in log or
  exception messages.
- The retry loops in `WolfTg/synchronous/session/session.py` and
  `WolfTg/asynchronous/session/session.py` must change together.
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
