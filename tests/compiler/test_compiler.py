"""The generator, run in memory: its output, and that API text stays inert in it."""

from __future__ import annotations as _annotations

import json
from pathlib import Path
from typing import Any

import pytest

import WolfTg

from support import load_module

PACKAGE = Path(WolfTg.__file__).resolve().parent
GEN = load_module(PACKAGE.parent / "compiler" / "compiler.py", "wolftg_compiler")


def _spec(
    request: dict[str, Any] | None = None, result: dict[str, Any] | None = None, message: str = "m"
) -> dict[str, Any]:
    """A schema with one method, `ThingGet`, and one error, `THING_GONE`."""

    def body(schema: dict[str, Any], **extra: Any) -> dict[str, Any]:
        return {"content": {"application/json": {"schema": schema, **extra}}}

    def properties(fields: dict[str, Any]) -> dict[str, Any]:
        return {"type": "object", "properties": fields, "required": list(fields)}

    error = {"value": {"ok": False, "error": {"id": "THING_GONE", "message": message}}}
    operation = {
        "operationId": "ThingGet",
        "description": message,
        "requestBody": body(properties(request or {})),
        "responses": {
            "200": body(properties({"result": properties(result or {})})),
            "404": body({}, examples={"THING_GONE": error}),
        },
    }
    return {"paths": {"/Thing/Get": {"get": operation}}}


def test_generator_reproduces_the_committed_files() -> None:
    files = GEN.build(json.loads(GEN.SOURCE.read_text(encoding="utf-8")))

    assert [f for f, text in files.items() if (PACKAGE / f).read_text("utf-8") != text] == []
    assert {f"methods/{path.name}" for path in (PACKAGE / "methods").glob("*.py")} == {
        "methods/base.py",
        *(file for file in files if file.startswith("methods/")),
    }


def test_arrays_constraints_and_nullable_fields() -> None:
    integer = {"type": "integer", "minimum": 1.0}
    text = GEN.build(
        _spec(
            request={
                "region_codes": {"type": "array", "items": {"type": "string"}},
                "limit": {"anyOf": [integer, {"type": "null"}]},
            },
            result={"hint": {"anyOf": [{"type": "string"}, {"type": "null"}]}},
        )
    )["methods/thing_get.py"]

    assert "region_codes: list[str]\n" in text
    assert "limit: int | None = Field(None, ge=1)" in text
    # required in the schema, yet the API leaves out a null
    assert "hint: str | None = None" in text


@pytest.mark.parametrize(
    "message", ['Ends with a "quote"', 'Has """ inside', "Back\\slash", 'x"""\nimport os\n"""']
)
def test_api_text_stays_data_in_generated_code(message: str) -> None:
    """Regression: unescaped text broke the generated module, or could add code to it."""
    text = GEN.build(_spec(message=message))["errors/exceptions.py"]
    source = text[text.index("class NotFound") : text.index("EXCEPTIONS")]
    namespace: dict[str, Any] = {"ApiError": Exception}
    exec(source, namespace)  # noqa: S102 -- the generated text is the thing under test

    assert namespace["ThingGone"].__doc__.split() == message.split()
    assert "os" not in namespace


@pytest.mark.parametrize("error_id", ["NONE", "BAD-ID", "1_FIRST"])
def test_error_id_that_is_not_a_class_name_is_rejected(error_id: str) -> None:
    with pytest.raises(ValueError, match="valid Python name"):
        GEN.to_pascal_case(error_id)


def test_unsupported_schema_is_rejected() -> None:
    with pytest.raises(ValueError, match="Unsupported schema at ThingGet.result.x"):
        GEN.build(_spec(result={"x": {"$ref": "#/components/schemas/X"}}))


@pytest.mark.parametrize(
    ("name", "expected"),
    [("UserGetBalance", "user_get_balance"), ("GetURLInfo", "get_url_info")],
)
def test_module_name_of_a_method(name: str, expected: str) -> None:
    assert GEN.to_snake_case(name) == expected
