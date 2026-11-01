"""Contract for the public API: `__all__`, star-imports and the single-sourced version.

The generated packages re-export whatever their submodules declare, so a name
missing from (or duplicated in) a generated `__all__` is caught here rather than
by a user's `from WolfTg.x import *`.
"""

from __future__ import annotations as _annotations

import importlib
import pathlib
import pkgutil
import re

import pytest

import WolfTg

# Every package that defines `__all__`.
PACKAGES = [
    "WolfTg",
    "WolfTg.methods",
    "WolfTg.types",
    "WolfTg.enums",
    "WolfTg.errors",
    "WolfTg.errors.exceptions",
    "WolfTg.synchronous",
    "WolfTg.synchronous.session",
    "WolfTg.asynchronous",
    "WolfTg.asynchronous.session",
    "WolfTg.utils",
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


@pytest.mark.parametrize("name", PACKAGES)
def test_star_import_matches_all(name: str) -> None:
    module = importlib.import_module(name)
    namespace: dict[str, object] = {}
    exec(f"from {name} import *", namespace)  # noqa: S102
    namespace.pop("__builtins__")
    assert set(namespace) == set(module.__all__)


@pytest.mark.parametrize("name", PACKAGES)
def test_all_is_unique_and_public(name: str) -> None:
    exported = importlib.import_module(name).__all__
    assert len(exported) == len(set(exported))
    assert [n for n in exported if n.startswith("_")] == []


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
    init = pathlib.Path(__file__).resolve().parent.parent / "WolfTg" / "__init__.py"
    match = re.search(HATCH_VERSION_PATTERN, init.read_text(encoding="utf-8"), re.MULTILINE)
    assert match is not None
    assert match.group("version") == WolfTg.__version__
