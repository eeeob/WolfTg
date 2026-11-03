"""The error generator writes API text into Python source; it must stay inert."""

from __future__ import annotations as _annotations

import importlib.util
import json
import sys
from pathlib import Path
from typing import Any

import pytest

import WolfTg

COMPILER = Path(WolfTg.__file__).resolve().parent.parent / "compiler" / "errors" / "compiler.py"


def _load() -> Any:
    spec = importlib.util.spec_from_file_location("wolftg_errors_compiler", COMPILER)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


GEN = _load()


@pytest.mark.parametrize(
    "doc", ['Ends with a "quote"', 'Has """ inside', "Back\\slash", 'x"""\nimport os\n"""']
)
def test_error_doc_and_id_stay_data_in_generated_code(doc: str) -> None:
    """Regression: the doc went into the class unescaped, so a quote broke the
    generated module and crafted text could add code to it."""

    source = GEN.CLASS_TEMPLATE.format_map(
        {
            "name": "Boom",
            "base_name": "Exception",
            "doc": GEN.escape_doc(doc),
            "id": json.dumps('A"B'),
        }
    )
    namespace: dict[str, Any] = {}
    exec(source, namespace)  # noqa: S102 -- the generated text is the thing under test

    assert namespace["Boom"].__doc__ == doc
    assert namespace["Boom"].ID == 'A"B'
    assert "os" not in namespace


@pytest.mark.parametrize("error_id", ["NONE", "BAD-ID", "1_FIRST"])
def test_error_id_that_is_not_a_class_name_is_rejected(error_id: str) -> None:
    with pytest.raises(ValueError, match="valid class name"):
        GEN.screaming_to_pascal(error_id)
