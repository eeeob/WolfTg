"""Contract for the public API: `__all__` and the single-sourced version.

The generated packages re-export whatever their submodules declare, so a name
missing from (or duplicated in) a generated `__all__` is caught here rather than
by a user's `from WolfTg.x import *`.
"""

from __future__ import annotations as _annotations

import importlib
import importlib.util
import pathlib
import pkgutil
import re

import pytest

import WolfTg

# The module that imports `requests` directly; without the `sync` extra they cannot load.
SYNC_ONLY = {"WolfTg.synchronous.session.requests"}


def _importable(name: str) -> bool:
    return name not in SYNC_ONLY or importlib.util.find_spec("requests") is not None


# Every module that defines `__all__`, discovered so a new one can't be skipped silently.
MODULES = [
    name
    for name in [
        "WolfTg",
        *(info.name for info in pkgutil.walk_packages(WolfTg.__path__, "WolfTg.")),
    ]
    if _importable(name) and hasattr(importlib.import_module(name), "__all__")
]

# Packages that re-export everything their submodules declare; the rest expose a deliberate subset.
AGGREGATORS = [
    "WolfTg.methods",
    "WolfTg.types",
    "WolfTg.enums",
    "WolfTg.errors",
    "WolfTg.errors.exceptions",
]

# hatchling's default pattern for reading the version from `WolfTg/__init__.py`.
HATCH_VERSION_PATTERN = r"""^(__version__|VERSION) *= *(['"])v?(?P<version>.+?)\2"""


def test_every_name_in_all_resolves() -> None:
    failures = []
    for name in MODULES:
        module = importlib.import_module(name)
        missing = [n for n in module.__all__ if not hasattr(module, n)]
        if missing:
            failures.append(f"{name}: unresolved {missing}")
    assert failures == [], "\n".join(failures)


def test_aggregators_are_discovered_modules() -> None:
    assert [name for name in AGGREGATORS if name not in MODULES] == []


def test_all_is_unique_and_public() -> None:
    failures = []
    for name in MODULES:
        exported = importlib.import_module(name).__all__
        duplicated = sorted({n for n in exported if exported.count(n) > 1})
        if duplicated:
            failures.append(f"{name}: duplicated {duplicated}")
        private = [n for n in exported if n.startswith("_")]
        if private:
            failures.append(f"{name}: private {private}")
    assert failures == [], "\n".join(failures)


@pytest.mark.parametrize("name", AGGREGATORS)
def test_aggregator_all_is_union_of_submodules(name: str) -> None:
    module = importlib.import_module(name)
    declared = [
        exported
        for info in pkgutil.iter_modules(module.__path__, f"{name}.")
        for exported in getattr(importlib.import_module(info.name), "__all__", ())
    ]
    # sorted lists, not sets, so a name declared by two submodules fails too
    assert sorted(declared) == sorted(module.__all__)


def test_version_is_readable_by_hatch_default_pattern() -> None:
    init = pathlib.Path(WolfTg.__file__).resolve()
    match = re.search(HATCH_VERSION_PATTERN, init.read_text(encoding="utf-8"), re.MULTILINE)
    assert match is not None
    assert match.group("version") == WolfTg.__version__
