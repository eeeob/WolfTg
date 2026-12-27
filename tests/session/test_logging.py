"""Retry-loop logs and errors never expose the API key or the request body."""

from __future__ import annotations as _annotations

import logging
from typing import TYPE_CHECKING, Any

import pytest

from WolfTg import Client
from WolfTg.errors import ResponseValidationError
from WolfTg.methods import TgAccountSetPassword

from support import OK_BODY, FakeSession, TimingOutSession, rate_limited_body

if TYPE_CHECKING:
    from support import SessionFactory

API_KEY = "K-must-not-be-logged"
PASSWORD = "pw-must-not-be-logged"


def _method() -> TgAccountSetPassword:
    return TgAccountSetPassword(password=PASSWORD, phone_number="+14155552671")


def _assert_no_secrets(text: str) -> None:
    assert API_KEY not in text
    assert PASSWORD not in text


async def test_timeouts_keep_secrets_out_of_logs_and_error(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Regression: the attempt logs and the final TimeoutError printed the whole request,
    including the X-API-Key header and the password in the body."""
    caplog.set_level(logging.DEBUG, logger="WolfTg")
    client = Client(api_key=API_KEY, session_factory=TimingOutSession)

    with pytest.raises(TimeoutError) as exc:
        await client(_method())

    assert "TgAccountSetPassword" in str(exc.value)
    _assert_no_secrets(str(exc.value))
    _assert_no_secrets(caplog.text)


async def test_rate_limit_logs_keep_secrets_out(
    session_factory: SessionFactory,
    caplog: pytest.LogCaptureFixture,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    caplog.set_level(logging.DEBUG, logger="WolfTg")

    async def no_sleep(s: Any) -> None:
        return None

    monkeypatch.setattr("asyncio.sleep", no_sleep)
    responses = [(429, rate_limited_body(1)), (200, OK_BODY)]
    client = Client(api_key=API_KEY, session_factory=session_factory(responses))

    # OK_BODY is not a TgAccountSetPassword result; only the logs before validation matter
    with pytest.raises(Exception):  # noqa: B017 -- any failure after the retry is fine here
        await client(_method(), retries=2, sleep_threshold=5)

    assert "Retrying" in caplog.text
    _assert_no_secrets(caplog.text)


async def test_request_data_repr_hides_headers_and_body(session_factory: SessionFactory) -> None:
    client = Client(api_key=API_KEY, session_factory=session_factory())
    with pytest.raises(ResponseValidationError):  # OK_BODY is another method's result
        await client(_method())

    assert isinstance(client.session, FakeSession)
    text = repr(client.session.last_request)

    assert "TgAccount/SetPassword" in text
    _assert_no_secrets(text)
