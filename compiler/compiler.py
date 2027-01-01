"""Generate `WolfTg/methods/` and `WolfTg/errors/exceptions.py` from the API's OpenAPI schema.

    python compiler/compiler.py <url>   # fetch the schema, save it, then generate
    python compiler/compiler.py         # generate from the saved `compiler/openapi.json`

Each API method gets one module holding its request class and its `{Method}Result`; the
anonymous objects nested in a result are written above it. The exceptions share one module: a
base class per HTTP status, and a class per error id with a typed model of its parameters.

Every module is rendered and parsed before anything on disk changes, so a schema the generator
does not understand fails the run and leaves the package as it was.
"""

from __future__ import annotations as _annotations

from dataclasses import dataclass, field
from http import HTTPStatus
from pathlib import Path
from typing import Any

import ast
import json
import keyword
import re
import sys
import urllib.request

# --- settings --------------------------------------------------------------
#
# The defaults generate WolfTg itself. To generate elsewhere, set them from another file; they are
# read when `main` runs:
#
#     from compiler import compiler
#
#     compiler.METHODS_DIR = Path("my_sdk/methods")
#     compiler.main()

BASE = Path(__file__).resolve().parent.parent

# The saved OpenAPI schema; `main(url)` rewrites it.
SOURCE = BASE / "compiler/openapi.json"
FETCH_TIMEOUT_SECONDS = 10

# The package that gets one module per API method, and the module of the exceptions.
METHODS_DIR = BASE / "WolfTg/methods"
ERRORS_PATH = BASE / "WolfTg/errors/exceptions.py"

# What the generated classes inherit, as (module to import from, class name). A relative module
# is resolved from the generated file.
OBJECT_BASE = ("..methods.base", "ApiObject")
METHOD_BASE = ("..methods.base", "ApiMethod")
ERROR_BASE = (".api_error", "ApiError")

# Import the exceptions WolfTg already has instead of writing them again, so that
# `except WolfTg.errors.NotFound` catches them too. Only for generating outside WolfTg. The class of
# an HTTP status is always WolfTg's, whatever `ERROR_BASE` is; any other one only when its
# parameters are the same.
REUSE_LIBRARY_ERRORS: bool = False

# The hand-written module in `METHODS_DIR`, and what it exports; None and () if there is none.
KEPT_MODULE: str | None = "base"
KEPT_EXPORTS: tuple[str, ...] = ("ApiMethod", "ApiObject", "ApiType", "Response")

# How a generated file starts. Only files starting with the marker are deleted on a new run.
GENERATED_MARKER = "# This file is auto-generated"
HEADER = f"{GENERATED_MARKER} by compiler/compiler.py.\n# Do not edit manually."

# --- constants -------------------------------------------------------------

INDENT = "    "

LIBRARY_ERRORS_PATH = BASE / "WolfTg/errors/exceptions.py"
LIBRARY_ERRORS_MODULE = "WolfTg.errors.exceptions"

PRIMITIVES = {"string": "str", "integer": "int", "number": "float", "boolean": "bool"}

# JSON Schema validation keyword -> pydantic `Field` keyword.
CONSTRAINTS = {
    "exclusiveMinimum": "gt",
    "exclusiveMaximum": "lt",
    "minimum": "ge",
    "maximum": "le",
    "minLength": "min_length",
    "maxLength": "max_length",
    "pattern": "pattern",
}

REQUIRED = object()  # sentinel: the field has no default


# --- rendering -------------------------------------------------------------


def literal(value: Any) -> str:
    """Render a JSON value as Python source, so API text can only ever be data."""
    # JSON string escapes are valid Python escapes too
    return json.dumps(value, ensure_ascii=False) if isinstance(value, str) else repr(value)


def identifier(name: str) -> str:
    """Return `name`, refusing one that cannot be written as a Python name."""
    if not name.isidentifier() or keyword.iskeyword(name):
        msg = f"Not a valid Python name from the API: {name!r}"
        raise ValueError(msg)

    return name


def to_pascal_case(name: str) -> str:
    """Turn a snake_case field or a SCREAMING_SNAKE error id into a PascalCase name."""
    return identifier("".join(word.capitalize() for word in name.split("_")))


def to_snake_case(name: str) -> str:
    """Turn a PascalCase method name into a module name."""
    return re.sub(r"(?<=[a-z0-9])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])", "_", name).lower()


def docstring(text: str) -> str:
    """Render `text` as an indented docstring, escaping anything that would break out."""
    # Every ", not only """: a single quote ending the line would close the docstring early
    first, *rest = text.replace("\\", "\\\\").replace('"', '\\"').split("\n")

    if not rest:
        return f'{INDENT}"""{first}"""'

    lines = [f'{INDENT}"""{first}', *(f"{INDENT}{line}".rstrip() for line in rest)]
    return "\n".join([*lines, f'{INDENT}"""'])


def derive_model_name(path: str) -> str:
    """Name an anonymous nested object after where it sits.

    `UserGetX.result.buy_options.value` -> `_UserGetXBuyOptions`
    """
    method, *parts = path.split(".")
    named = [part for part in parts if part not in ("result", "value", "item")]
    return "_" + method + "".join(to_pascal_case(part) for part in named or ["item"])


def render_all(names: list[str]) -> str:
    """Render an `__all__` tuple listing `names`, one per line."""
    return "__all__ = (\n" + "".join(f"{INDENT}{literal(name)},\n" for name in names) + ")"


def render_field(constraints: dict[str, Any], *args: str) -> str:
    """Render a pydantic `Field(...)` call; `args` go before the constraints."""
    keywords = (f"{key}={literal(value)}" for key, value in constraints.items())
    return f"Field({', '.join([*args, *keywords])})"


@dataclass
class ModelField:
    """One field of a generated class."""

    name: str
    type_expr: str
    default: Any = REQUIRED
    constraints: dict[str, Any] = field(default_factory=dict)
    doc: str | None = None

    def render(self) -> str:
        """Render the field line and its docstring."""
        line = f"{INDENT}{self.name}: {self.type_expr}"

        if self.constraints:
            args = [] if self.default is REQUIRED else [literal(self.default)]
            line += f" = {render_field(self.constraints, *args)}"
        elif self.default is not REQUIRED:
            line += f" = {literal(self.default)}"

        return f"{line}\n{docstring(self.doc)}" if self.doc else line


class Module:
    """The classes of one generated file, and the names they need imported."""

    def __init__(self) -> None:
        """Start empty."""
        self.classes: dict[str, str] = {}
        self.symbols: set[str] = set()
        # Every name the module may import, and the module it comes from
        self.import_sources = {
            "Annotated": "typing",
            "Any": "typing",
            "Literal": "typing",
            "Field": "pydantic",
        }
        for source, name in (ERROR_BASE, OBJECT_BASE, METHOD_BASE):
            self.import_sources[name] = source

    def use(self, expr: str) -> str:
        """Import every known name in the type expression `expr`, and return it."""
        # What is inside Literal["buy"] is data, not names
        unquoted = re.sub(r'"(?:[^"\\]|\\.)*"', " ", expr)
        self.symbols |= self.import_sources.keys() & set(re.findall(r"\w+", unquoted))
        return expr

    def add_class(
        self, name: str, base: str, *, doc: str = "", attrs: str = "", fields: list[ModelField]
    ) -> None:
        """Add a class; the ones it refers to must already be there."""
        if identifier(name) in self.classes:
            msg = f"Two generated classes are named {name}"
            raise ValueError(msg)

        self.use(base)
        for item in fields:
            self.use(item.type_expr)
            if item.constraints:
                self.symbols.add("Field")

        blocks = [docstring(doc) if doc else "", attrs, *(item.render() for item in fields)]
        body = "\n\n".join(filter(None, blocks)) or f"{INDENT}pass"
        self.classes[name] = f"class {name}({base}):\n{body}"

    def render(self, *extra: str) -> str:
        """Render the whole file; `extra` blocks go between the classes and `__all__`."""
        names_by_module: dict[str, list[str]] = {}
        for symbol, module in self.import_sources.items():
            if symbol in self.symbols:
                names_by_module.setdefault(module, []).append(symbol)

        imports = "\n".join(
            f"from {module} import {', '.join(sorted(names))}"
            for module, names in names_by_module.items()
        )
        exported = [name for name in self.classes if not name.startswith("_")]
        blocks = [f"{HEADER}\n\n{imports}", *self.classes.values(), *extra, render_all(exported)]
        return "\n\n\n".join(blocks) + "\n"


# --- JSON Schema -> Python -------------------------------------------------


def read_constraints(schema: dict) -> dict[str, Any]:
    """Read the constraints written on `schema` itself, as pydantic `Field` keywords."""
    return {
        CONSTRAINTS[key]: int(value) if isinstance(value, float) and value.is_integer() else value
        for key, value in schema.items()
        if key in CONSTRAINTS
    }


def is_wide_union(schema: dict) -> bool:
    """Tell whether `schema` accepts two types or more, besides null."""
    return sum(member.get("type") != "null" for member in schema.get("anyOf", ())) > 1


def compile_type(schema: dict, path: str, module: Module) -> str:
    """Compile a schema node into a type expression, adding nested objects to `module`.

    `path` locates the node, and names the nested objects.
    """
    if "enum" in schema:
        return f"Literal[{', '.join(literal(value) for value in schema['enum'])}]"

    if members := schema.get("anyOf"):
        # `None` last, as `X | None`
        members = sorted(members, key=lambda member: member.get("type") == "null")
        exprs = []
        for member in members:
            expr = compile_type(member, path, module)
            # On the whole field, the constraint of one type would be applied to the others too
            if is_wide_union(schema) and (constraints := read_constraints(member)):
                expr = f"Annotated[{expr}, {render_field(constraints)}]"
            exprs.append(expr)
        return " | ".join(dict.fromkeys(exprs))

    kind = schema.get("type")

    if kind == "object" and "properties" in schema:
        model_name = derive_model_name(path)
        module.add_class(model_name, OBJECT_BASE[1], fields=compile_fields(schema, path, module))
        return model_name

    if kind == "object":
        values = schema.get("additionalProperties")
        if not isinstance(values, dict) or not values:
            return "dict[str, Any]"
        key = compile_type(schema.get("propertyNames", {"type": "string"}), path, module)
        return f"dict[{key}, {compile_type(values, f'{path}.value', module)}]"

    if kind == "array":
        return f"list[{compile_type(schema['items'], f'{path}.item', module)}]"

    if kind == "null":
        return "None"

    if kind in PRIMITIVES:
        return PRIMITIVES[kind]

    # Fail loudly: silently mapping an unknown type to Any would hide a schema change
    msg = f"Unsupported schema at {path}: {schema}"
    raise ValueError(msg)


def compile_fields(schema: dict, path: str, module: Module) -> list[ModelField]:
    """Build the fields of an object schema, required ones first."""
    fields = []

    for name, node in schema.get("properties", {}).items():
        type_expr = compile_type(node, f"{path}.{name}", module)
        nullable = type_expr.endswith("| None")

        # A field that may be null is left out of the response instead, `required` or not.
        if "default" in node:
            default = node["default"]
        elif name in schema.get("required", ()) and not nullable:
            default = REQUIRED
        else:
            default = None

        if default is None and not nullable:
            type_expr += " | None"

        constraints = read_constraints(node)
        if not is_wide_union(node):
            # The constraints of `X | null` sit on the `X` member
            for member in node.get("anyOf", ()):
                constraints |= read_constraints(member)

        fields.append(
            ModelField(identifier(name), type_expr, default, constraints, node.get("description"))
        )

    return sorted(fields, key=lambda item: item.default is not REQUIRED)


# --- errors ----------------------------------------------------------------


@dataclass
class ErrorSpec:
    """An error the API documents: `id` is None for the general error of its status."""

    status: int
    id: str | None
    message: str
    parameters: dict | None

    @property
    def base_name(self) -> str:
        """The class of every error with this status."""
        return "".join(word.capitalize() for word in HTTPStatus(self.status).phrase.split())

    @property
    def name(self) -> str:
        """The exception class raised for this error."""
        return to_pascal_case(self.id) if self.id else self.base_name


def read_errors(operation: dict, spec: dict) -> list[ErrorSpec]:
    """List the errors one operation documents, by status and then name."""
    errors = []

    for status, response in operation["responses"].items():
        if not status.isdigit() or int(status) < HTTPStatus.BAD_REQUEST:
            continue

        for example in response["content"]["application/json"].get("examples", {}).values():
            if ref := example.get("$ref"):
                example = spec["components"]["examples"][ref.rsplit("/", 1)[1]]  # noqa: PLW2901 -- the example itself, resolved
            error = example["value"]["error"]
            errors.append(
                ErrorSpec(int(status), error["id"], error["message"], example.get("x-parameters"))
            )

    return sorted(errors, key=lambda error: (error.status, error.name))


def find_names(node: ast.AST) -> set[str]:
    """Collect every name the code of `node` refers to."""
    return {item.id for item in ast.walk(node) if isinstance(item, ast.Name)}


def describe_class(node: ast.ClassDef) -> list[str]:
    """Render what defines a class, without its docstrings: the API may reword them."""
    parts = [*node.bases, *node.body]
    return [ast.unparse(part) for part in parts if not isinstance(part, ast.Expr)]


def reuse_library_classes(module: Module, table: str) -> None:
    """Replace the classes of `module` that WolfTg already has with imports."""
    if ERRORS_PATH.resolve() == LIBRARY_ERRORS_PATH:
        msg = "REUSE_LIBRARY_ERRORS needs another ERRORS_PATH: WolfTg cannot import from itself"
        raise ValueError(msg)

    library = {
        node.name: node
        for node in ast.parse(LIBRARY_ERRORS_PATH.read_text(encoding="utf-8")).body
        if isinstance(node, ast.ClassDef)
    }
    reused: set[str] = set()

    # A class comes after the ones it refers to, so those are already decided
    for name, text in module.classes.items():
        node = ast.parse(text).body[0]
        if not isinstance(node, ast.ClassDef) or name not in library:
            continue
        is_status_class = ast.unparse(node.bases[0]) == ERROR_BASE[1]
        needs_own = (find_names(node) & module.classes.keys()) - reused
        is_same = not needs_own and describe_class(node) == describe_class(library[name])
        if is_status_class or is_same:
            reused.add(name)

    module.classes = {name: text for name, text in module.classes.items() if name not in reused}
    module.import_sources |= dict.fromkeys(reused, LIBRARY_ERRORS_MODULE)
    code = ast.parse("\n".join([*module.classes.values(), table]))
    module.symbols = find_names(code) & module.import_sources.keys()


def build_exceptions(errors: list[ErrorSpec]) -> str:
    """Render the module of the exceptions."""
    module = Module()
    by_status: dict[int, dict[str | None, ErrorSpec]] = {}
    status_by_id: dict[str, int] = {}

    for error in sorted(errors, key=lambda error: (error.status, error.name)):
        if error.id and status_by_id.setdefault(error.id, error.status) != error.status:
            msg = f"{error.id} has two statuses: {status_by_id[error.id]} and {error.status}"
            raise ValueError(msg)
        by_status.setdefault(error.status, {})[error.id] = error

    table = f"EXCEPTIONS: dict[int, dict[str | None, type[{ERROR_BASE[1]}]]] = {{\n"

    for status, error_by_id in by_status.items():
        phrase = HTTPStatus(status).phrase
        general = ErrorSpec(status, None, phrase, None)
        specific = [error for error in error_by_id.values() if error.id]

        # An id named like its status (TOO_MANY_REQUESTS) shares the class of the status.
        shared = next((e for e in specific if e.name == general.name), general)
        table += f"{INDENT}{status}: {{\n{INDENT * 2}None: {general.name},\n"

        for error in (shared, *(e for e in specific if e is not shared)):
            attrs = []
            if error is shared:
                attrs += [f"CODE = {status}", f"NAME = {literal(phrase)}"]
            if error.id:
                attrs.append(f"ID = {literal(error.id)}")
                table += f"{INDENT * 2}{literal(error.id)}: {error.name},\n"
            if error.parameters:
                model = f"{error.name}Parameters"
                fields = compile_fields(error.parameters, error.name, module)
                module.add_class(model, OBJECT_BASE[1], fields=fields)
                attrs += [f"PARAMETERS_TYPE = {model}", f"parameters: {model}"]

            module.add_class(
                error.name,
                ERROR_BASE[1] if error is shared else general.name,
                doc=error.message,
                attrs="\n".join(INDENT + attr for attr in attrs),
                fields=[],
            )

        table += f"{INDENT}}},\n"

    module.symbols.add(ERROR_BASE[1])
    table += "}"
    if REUSE_LIBRARY_ERRORS:
        reuse_library_classes(module, table)
    return module.render(table)


# --- methods ---------------------------------------------------------------


def build_method(path: str, verb: str, operation: dict, errors: list[ErrorSpec]) -> str:
    """Render the module of one API method: its result, then its request class."""
    module = Module()
    name = identifier(operation["operationId"])
    result_name = f"{name}Result"

    if operation.get("parameters"):
        msg = f"{name} takes URL parameters; only a JSON body is supported"
        raise ValueError(msg)

    envelope = operation["responses"]["200"]["content"]["application/json"]["schema"]
    result = envelope["properties"]["result"]
    module.add_class(
        result_name,
        OBJECT_BASE[1],
        doc=result.get("description", ""),
        fields=compile_fields(result, f"{name}.result", module),
    )

    body = operation.get("requestBody", {}).get("content", {}).get("application/json", {})
    raises = "\n".join(
        ["Raises:", *(f"{INDENT}{e.name}: ({e.status}) {e.message}" for e in errors)]
    )
    module.add_class(
        name,
        f"{METHOD_BASE[1]}[{result_name}]",
        doc="\n\n".join(filter(None, [operation.get("description"), raises if errors else ""])),
        attrs="\n".join(
            [
                f"{INDENT}__returning__ = {result_name}",
                f"{INDENT}__request_method__ = {literal(verb.upper())}",
                f"{INDENT}__request_path__ = {literal(path.lstrip('/'))}",
            ]
        ),
        fields=compile_fields(body.get("schema", {}), f"{name}.request", module),
    )
    return module.render()


# --- driver ----------------------------------------------------------------


def build(spec: dict) -> dict[Path, str]:
    """Render every generated file, as {path: text}."""
    files: dict[Path, str] = {}
    all_errors: list[ErrorSpec] = []
    names: list[str] = []

    for path, operations in spec["paths"].items():
        for verb, operation in operations.items():
            errors = read_errors(operation, spec)
            all_errors += errors
            name = operation["operationId"]
            names.append(name)
            file = METHODS_DIR / f"{to_snake_case(name)}.py"
            files[file] = build_method(path, verb, operation, errors)

    if len(files) != len(names):
        msg = "Two API methods share one module name"
        raise ValueError(msg)

    kept = [KEPT_MODULE] if KEPT_MODULE else []
    modules = sorted([*kept, *(to_snake_case(name) for name in names)])
    exported = sorted([*KEPT_EXPORTS, *names, *(f"{name}Result" for name in names)])
    imports = "\n".join(f"from .{module} import *" for module in modules)

    files[METHODS_DIR / "__init__.py"] = f"{HEADER}\n\n{imports}\n\n\n{render_all(exported)}\n"
    files[ERRORS_PATH] = build_exceptions(all_errors)

    for file, text in files.items():
        ast.parse(text, str(file))

    return files


def main(url: str | None = None) -> None:
    """Regenerate the files, from the schema at `url` or from the saved one."""
    if url is None:
        spec = json.loads(SOURCE.read_text(encoding="utf-8"))
    else:
        with urllib.request.urlopen(url, timeout=FETCH_TIMEOUT_SECONDS) as response:
            spec = json.load(response)

    files = build(spec)

    if url is not None:
        text = json.dumps(spec, indent=2, ensure_ascii=False) + "\n"
        SOURCE.write_text(text, encoding="utf-8", newline="\n")

    for file in METHODS_DIR.glob("*.py"):
        if file.read_bytes().startswith(GENERATED_MARKER.encode()):
            file.unlink()

    for file, text in files.items():
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(text, encoding="utf-8", newline="\n")

    print(f"Generated {len(files)} files in {METHODS_DIR} and {ERRORS_PATH}")


if __name__ == "__main__":
    main(*sys.argv[1:2])
