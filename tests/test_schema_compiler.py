"""The schema generator, run in memory against the committed source.json.

Guards the switch from the generator's own snake()/pascal()/dict.fromkeys
helpers to pytrove's to_snake_case/to_pascal_case/dedupe: any change in how
pytrove names things shows up here as a diff against the committed tree.
"""

from __future__ import annotations as _annotations

import importlib.util
import json
import sys
from pathlib import Path
from typing import Any

import pytest
from pytrove import to_pascal_case, to_snake_case

ROOT = Path(__file__).resolve().parent.parent
COMPILER = ROOT / "compiler" / "schema" / "compiler.py"


def _load() -> Any:
    spec = importlib.util.spec_from_file_location("wolftg_schema_compiler", COMPILER)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _generate() -> tuple[Any, dict[str, str]]:
    """Everything the generator would write, as {relative path: text}; nothing touches disk."""

    gen = _load()
    out: dict[str, str] = {}

    gen.reset = lambda package: None
    gen.write = lambda relative, *blocks: out.__setitem__(
        relative, "\n\n".join(b for b in blocks if b).strip() + "\n"
    )

    registry = gen.build(json.loads(gen.SOURCE.read_text(encoding=gen.ENCODING)))
    table = registry.symbol_table()

    for unit in registry.units:
        gen.emit_unit(unit, table)

    # same package __init__ pass as gen.start()
    for package in gen.PACKAGES:
        units = [u for u in registry.units if u.package == package]
        kept = gen.base_exports(package)
        modules = [u.module for u in units] + ([gen.KEPT_MODULE] if kept else [])
        exported = [u.name for u in units if not u.name.startswith(gen.PRIVATE_PREFIX)] + kept
        gen.emit_init(package, modules, exported)

    return gen, out


GEN, OUT = _generate()


# --- whole output -----------------------------------------------------------


def test_generator_reproduces_the_committed_tree() -> None:
    assert OUT, "generator produced nothing"

    mismatched = [
        relative
        for relative, text in OUT.items()
        if (ROOT / "WolfTg" / relative).read_text(encoding="utf-8") != text
    ]
    assert mismatched == []


def test_every_committed_generated_module_is_still_produced() -> None:
    committed = {
        f"{package}/{path.name}"
        for package in GEN.PACKAGES
        for path in (ROOT / "WolfTg" / package).glob("*.py")
        if path.stem != GEN.KEPT_MODULE
    }
    assert committed == {relative for relative in OUT if relative.split("/")[0] in GEN.PACKAGES}


# --- naming rules the generator relies on -----------------------------------


@pytest.mark.parametrize(
    "name,module",
    [
        ("GetBalance", "get_balance"),
        ("GetCountryInfoResult", "get_country_info_result"),
        ("AccountSection", "account_section"),
        ("BuySessionType", "buy_session_type"),
        # Regression: the old snake() turned this into "___private"
        ("_Private", "_private"),
    ],
)
def test_module_names(name: str, module: str) -> None:
    assert to_snake_case(name) == module


@pytest.mark.parametrize(
    "text,class_name",
    [
        ("PHONE_NUMBER_INVALID", "PhoneNumberInvalid"),
        ("TOO_MANY_REQUESTS", "TooManyRequests"),
        ("buy_options", "BuyOptions"),
        ("result", "Result"),
        ("getCountryInfo", "GetCountryInfo"),
    ],
)
def test_class_names(text: str, class_name: str) -> None:
    assert to_pascal_case(text) == class_name


def test_map_key_names_keep_first_seen_order() -> None:
    assert GEN.map_key_names("{section: {country_code: {section: price}}}") == [
        "section",
        "country_code",
    ]
