"""The generator, run in memory: its output, and that API text stays inert in it."""

from __future__ import annotations as _annotations

import json
from pathlib import Path
from typing import Any

import pytest

from pydantic import ValidationError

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

    assert [file for file, text in files.items() if file.read_text("utf-8") != text] == []
    assert {*(PACKAGE / "methods").glob("*.py"), PACKAGE / "errors/exceptions.py"} == {
        PACKAGE / "methods/base.py",
        *files,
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
    )[GEN.METHODS_DIR / "thing_get.py"]

    assert "region_codes: list[str]\n" in text
    assert "limit: int | None = Field(None, ge=1)" in text
    # required in the schema, yet the API leaves out a null
    assert "hint: str | None = None" in text


PRICE = {"anyOf": [{"type": "number", "exclusiveMinimum": 0.0}, {"type": "string"}]}


def test_constraint_in_a_union_stays_on_its_own_type(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Regression: `gt` was applied to the whole union, so a string value raised TypeError."""
    monkeypatch.setattr(GEN, "OBJECT_BASE", ("WolfTg.methods.base", "ApiObject"))
    monkeypatch.setattr(GEN, "METHOD_BASE", ("WolfTg.methods.base", "ApiMethod"))
    text = GEN.build(_spec(request={"price": PRICE}))[GEN.METHODS_DIR / "thing_get.py"]

    assert "    price: Annotated[float, Field(gt=0)] | str\n" in text
    assert "from typing import Annotated\nfrom pydantic import Field\n" in text

    path = tmp_path / "thing_get.py"
    path.write_text(text, encoding="utf-8")
    thing_get = load_module(path, "generated_thing_get").ThingGet
    assert thing_get(price=10).price == 10
    assert thing_get(price="10.50").price == "10.50"
    with pytest.raises(ValidationError):
        thing_get(price=0)


@pytest.mark.parametrize(
    ("schema", "expected"),
    [
        (
            {"anyOf": [{"type": "null"}, *PRICE["anyOf"]]},
            "price: Annotated[float, Field(gt=0)] | str | None = None",
        ),
        # written on the field itself, so it stays there
        (
            {"anyOf": [{"type": "integer"}, {"type": "number", "maximum": 9}], "minimum": 1},
            "price: int | Annotated[float, Field(le=9)] = Field(ge=1)",
        ),
        (
            {"anyOf": [{"type": "number", "exclusiveMinimum": 0}, {"type": "null"}]},
            "price: float | None = Field(None, gt=0)",
        ),
    ],
)
def test_union_constraints_are_rendered_where_they_belong(
    schema: dict[str, Any], expected: str
) -> None:
    text = GEN.build(_spec(request={"price": schema}))[GEN.METHODS_DIR / "thing_get.py"]

    assert f"    {expected}\n" in text


@pytest.mark.parametrize(
    "message", ['Ends with a "quote"', 'Has """ inside', "Back\\slash", 'x"""\nimport os\n"""']
)
def test_api_text_stays_data_in_generated_code(message: str) -> None:
    """Regression: unescaped text broke the generated module, or could add code to it."""
    text = GEN.build(_spec(message=message))[GEN.ERRORS_PATH]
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


def test_settings_changed_from_another_file_are_used(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    source, methods, errors = tmp_path / "api.json", tmp_path / "sdk/methods", tmp_path / "sdk/e.py"
    source.write_text(json.dumps(_spec()), encoding="utf-8")
    methods.mkdir(parents=True)
    (methods / "mine.py").write_text("x = 1\n")
    (methods / "old_method.py").write_text(GEN.HEADER)
    for name, value in {
        "SOURCE": source,
        "METHODS_DIR": methods,
        "ERRORS_PATH": errors,
        "OBJECT_BASE": ("my_sdk.base", "MyObject"),
        "METHOD_BASE": ("my_sdk.base", "MyMethod"),
        "ERROR_BASE": ("my_sdk.base", "MyError"),
        "KEPT_MODULE": None,
        "KEPT_EXPORTS": (),
    }.items():
        monkeypatch.setattr(GEN, name, value)

    GEN.main()

    # the stale generated module is gone, the hand-written one is not
    assert {file.name for file in methods.iterdir()} == {"__init__.py", "mine.py", "thing_get.py"}
    assert 'import *\n\n\n__all__ = (\n    "ThingGet",\n    "ThingGetResult",\n)' in (
        methods / "__init__.py"
    ).read_text("utf-8")
    method_text = (methods / "thing_get.py").read_text("utf-8")
    assert "from my_sdk.base import MyMethod, MyObject\n" in method_text
    assert "class ThingGet(MyMethod[ThingGetResult]):" in method_text
    assert "class NotFound(MyError):" in errors.read_text("utf-8")


# --- REUSE_LIBRARY_ERRORS ---


def _build_reusing_errors(
    spec: dict[str, Any], path: Path, monkeypatch: pytest.MonkeyPatch
) -> dict[str, Any]:
    """Run the exceptions generated from `spec` for a file outside WolfTg."""
    monkeypatch.setattr(GEN, "ERRORS_PATH", path)
    monkeypatch.setattr(GEN, "OBJECT_BASE", ("WolfTg.methods.base", "ApiObject"))
    monkeypatch.setattr(GEN, "ERROR_BASE", ("WolfTg.errors.api_error", "ApiError"))
    monkeypatch.setattr(GEN, "REUSE_LIBRARY_ERRORS", True)
    namespace: dict[str, Any] = {"__name__": "my_sdk.errors"}
    exec(GEN.build(spec)[path], namespace)  # noqa: S102 -- the generated text is the thing under test
    return namespace


def test_errors_the_library_has_are_imported_from_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    spec = json.loads(GEN.SOURCE.read_text(encoding="utf-8"))
    namespace = _build_reusing_errors(spec, tmp_path / "errors.py", monkeypatch)

    assert namespace["EXCEPTIONS"] == WolfTg.errors.exceptions.EXCEPTIONS
    assert namespace["__all__"] == ()


def test_new_and_changed_errors_are_written_under_the_library_status_class(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    spec = _spec()
    examples = {
        "changed": ("TG_ACCOUNT_FLOOD_WAIT", {"added": {"type": "string"}}),
        "reworded": ("INSUFFICIENT_BALANCE", None),
    }
    spec["paths"]["/Thing/Get"]["get"]["responses"]["409"] = {
        "content": {
            "application/json": {
                "examples": {
                    key: {
                        "value": {"error": {"id": error_id, "message": "new text"}},
                        "x-parameters": fields and {"type": "object", "properties": fields},
                    }
                    for key, (error_id, fields) in examples.items()
                }
            }
        }
    }
    namespace = _build_reusing_errors(spec, tmp_path / "errors.py", monkeypatch)

    assert namespace["InsufficientBalance"] is WolfTg.errors.InsufficientBalance
    assert namespace["TgAccountFloodWait"] is not WolfTg.errors.TgAccountFloodWait
    assert issubclass(namespace["TgAccountFloodWait"], WolfTg.errors.Conflict)
    assert "added" in namespace["TgAccountFloodWaitParameters"].model_fields
    assert issubclass(namespace["ThingGone"], WolfTg.errors.NotFound)
    assert namespace["__all__"] == (
        "ThingGone",
        "TgAccountFloodWaitParameters",
        "TgAccountFloodWait",
    )


def test_library_cannot_reuse_its_own_errors(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(GEN, "REUSE_LIBRARY_ERRORS", True)

    with pytest.raises(ValueError, match="another ERRORS_PATH"):
        GEN.build(_spec())
