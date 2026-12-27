from __future__ import annotations as _annotations

from typing import TYPE_CHECKING

import pytest

from WolfTg import errors
from WolfTg.errors import ApiError, UnknownError
from WolfTg.errors.exceptions import EXCEPTIONS
from WolfTg.methods import Response
from WolfTg.methods.base import ResponseError

if TYPE_CHECKING:
    from pydantic import JsonValue


def _make_response(error_id: str | None, parameters: JsonValue = None) -> Response:
    error = ResponseError(id=error_id, message="boom", parameters=parameters)
    return Response(ok=False, error=error)


@pytest.mark.parametrize(
    "status_code,error_id",
    [(status_code, error_id) for status_code, ids in EXCEPTIONS.items() for error_id in ids],
)
def test_every_documented_error_raises_its_class(status_code: int, error_id: str | None) -> None:
    error_cls = EXCEPTIONS[status_code][error_id]

    with pytest.raises(error_cls, match="boom") as exc_info:
        ApiError.raise_it(status_code, _make_response(error_id), "SomeMethod")

    assert type(exc_info.value) is error_cls
    assert exc_info.value.error_id == error_id
    assert issubclass(error_cls, EXCEPTIONS[status_code][None])


@pytest.mark.parametrize("status_code", list(EXCEPTIONS))
def test_unknown_id_raises_the_class_of_the_status(status_code: int) -> None:
    with pytest.raises(EXCEPTIONS[status_code][None]) as exc_info:
        ApiError.raise_it(status_code, _make_response("SOMETHING_NEW"), "SomeMethod")

    assert exc_info.value.error_id == "SOMETHING_NEW"


def test_parameters_are_typed_and_a_missing_hint_is_none() -> None:
    response = _make_response(
        "TG_ACCOUNT_PASSWORD_INVALID", {"remaining_attempts": 2, "expires_at": 1754870400}
    )

    with pytest.raises(errors.TgAccountPasswordInvalid) as exc_info:
        ApiError.raise_it(400, response)

    parameters = exc_info.value.parameters
    assert isinstance(parameters, errors.TgAccountPasswordInvalidParameters)
    assert (parameters.remaining_attempts, parameters.hint) == (2, None)


@pytest.mark.parametrize("parameters", [None, "x", {"remaining_attempts": "many"}])
def test_unexpected_parameters_still_raise_the_api_error(parameters: JsonValue) -> None:
    """Regression: a value that did not fit the error used to replace it with a TypeError."""

    with pytest.raises(errors.TgAccountPasswordInvalid):
        ApiError.raise_it(400, _make_response("TG_ACCOUNT_PASSWORD_INVALID", parameters))


def test_unknown_status_code_raises_unknown_error() -> None:
    with pytest.raises(UnknownError, match="HTTP 418: boom"):
        ApiError.raise_it(418, _make_response("X"), "SomeMethod")
