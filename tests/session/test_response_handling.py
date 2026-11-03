"""How raw HTTP status + body pairs are turned into results or errors."""

from __future__ import annotations as _annotations

from typing import TYPE_CHECKING

import pytest

from WolfTg import Client
from WolfTg.methods import GetBalance
from WolfTg.errors import (
    ApiError,
    InternalServerError,
    InvalidResponseError,
    ResponseValidationError,
    UnknownError,
)

from support import OK_BODY

if TYPE_CHECKING:
    from WolfTg.types import GetBalanceResult

    from support import SessionFactory


async def _call(session_factory: SessionFactory, status: int, body: str) -> GetBalanceResult:
    client = Client(api_key="K", session_factory=session_factory(responses=[(status, body)]))
    return await client(GetBalance())


@pytest.mark.parametrize("status", [200, 201, 226])
async def test_success_statuses_return_the_result(
    session_factory: SessionFactory, status: int
) -> None:
    """200..226 (OK..IM_USED) is the success window."""

    assert (await _call(session_factory, status, OK_BODY)).total == 1.0


@pytest.mark.parametrize("status", [300, 302, 400, 500])
async def test_non_success_statuses_raise(session_factory: SessionFactory, status: int) -> None:
    with pytest.raises(ApiError):
        await _call(session_factory, status, OK_BODY)


async def test_ok_true_without_result_returns_none(session_factory: SessionFactory) -> None:
    assert await _call(session_factory, 200, '{"ok": true}') is None


async def test_success_status_with_ok_false_still_raises(session_factory: SessionFactory) -> None:
    with pytest.raises(UnknownError):
        await _call(session_factory, 200, '{"ok": false, "error_id": "X", "message": "m"}')


async def test_error_status_with_ok_true_still_raises(session_factory: SessionFactory) -> None:
    with pytest.raises(InternalServerError):
        await _call(session_factory, 500, OK_BODY)


async def test_malformed_json_raises_invalid_response(session_factory: SessionFactory) -> None:
    """Regression: the status was dropped, so a proxy's 502 page looked like a library bug."""

    with pytest.raises(InvalidResponseError, match="HTTP 502"):
        await _call(session_factory, 502, "<html>gateway error</html>")


async def test_result_failing_schema_raises_response_validation_error(
    session_factory: SessionFactory,
) -> None:
    with pytest.raises(ResponseValidationError):
        await _call(session_factory, 200, '{"ok": true, "result": {"total": "not-a-number"}}')


async def test_failed_response_missing_error_id_is_a_validation_error(
    session_factory: SessionFactory,
) -> None:
    """The envelope requires message + error_id whenever ok is false."""

    with pytest.raises(ResponseValidationError, match="HTTP 400"):
        await _call(session_factory, 400, '{"ok": false, "message": "no id"}')


async def test_error_message_names_the_failing_method(session_factory: SessionFactory) -> None:
    with pytest.raises(ApiError) as exc_info:
        await _call(session_factory, 500, OK_BODY)

    assert "GetBalance" in str(exc_info.value)


async def test_empty_body_raises_invalid_response(session_factory: SessionFactory) -> None:
    with pytest.raises(InvalidResponseError):
        await _call(session_factory, 200, "")
