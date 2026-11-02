"""Fetch the API's error and schema dumps, then run both generators on them."""

from __future__ import annotations as _annotations
from pathlib import Path
from typing import TYPE_CHECKING

import importlib.util
import json
import sys
import urllib.request

if TYPE_CHECKING:
    from types import ModuleType

BASE_URL = "https://wolf-tg.com"
BASE = Path(__file__).parent.parent

ERRORS = (BASE / "compiler/errors/source.json", f"{BASE_URL}/api/json_errors", 5, "start")
SCHEMA = (BASE / "compiler/schema/source.json", f"{BASE_URL}/api/json_schema", 5, "start")


def import_module_from_path(path: Path) -> ModuleType:
    """Load the Python file at `path` as a module, named after its stem."""
    spec = importlib.util.spec_from_file_location(path.stem, path)

    if spec is None or spec.loader is None:
        msg = f"Cannot load module from: {path}"
        raise ImportError(msg)

    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)

    return module


def start() -> None:
    """Refresh each `source.json` from the API and regenerate from it.

    A failed fetch or generator run is printed and skipped, not raised.
    """
    for file, url, timeout, func_name in (ERRORS, SCHEMA):
        # urlopen يرمي HTTPError لأي status >= 400، كما كان raise_for_status
        try:
            with urllib.request.urlopen(url, timeout=timeout) as response:
                data = json.load(response)
        except Exception as e:
            print(e)
            continue

        file.write_text(json.dumps(data, indent=4, ensure_ascii=False), encoding="utf-8")

        try:
            module = import_module_from_path(file.with_name("compiler.py"))
            getattr(module, func_name)()
        except Exception as e:
            print(e)


if __name__ == "__main__":
    start()
