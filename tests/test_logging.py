"""Retry-loop logs and errors never expose the API key or the request body."""

from __future__ import annotations as _annotations

import logging
from typing import TYPE_CHECKING, Any

import pytest

from WolfTg import AsyncClient, Client
from WolfTg.methods import SetPasswordAccount

from .conftest import OK_BODY, FakeAsyncSession, FakeSession, rate_limited_body

if TYPE_CHECKING:
    from pytrove.typings import Number

    from WolfTg.models import RequestData

    from .conftest import AsyncFactory, SyncFactory

API_KEY = "K-must-not-be-logged"
PASSWORD = "pw-must-not-be-logged"


def _method() -> SetPasswordAccount:
    return SetPasswordAccount(password=PASSWORD, phone_number="+14155552671")


def _assert_no_secrets(text: str) -> None:
    assert API_KEY not in text
    assert PASSWORD not in text


class _TimingOut(FakeSession):
    def make_request(
        self, request_data: RequestData, *, timeout: Number | None = None
    ) -> tuple[int, str]:
        raise TimeoutError


class _AsyncTimingOut(FakeAsyncSession):
    async def make_request(
        self, request_data: RequestData, *, timeout: Number | None = None
    ) -> tuple[int, str]:
        raise TimeoutError


def test_timeouts_keep_secrets_out_of_logs_and_error(caplog: pytest.LogCaptureFixture) -> None:
    """Regression: the attempt logs and the final TimeoutError printed the whole request,
    including the X-API-Key header and the password in the body."""
    caplog.set_level(logging.DEBUG, logger="WolfTg")
    client = Client(api_key=API_KEY, session_factory=_TimingOut)

    with pytest.raises(TimeoutError) as exc:
        client(_method(), retries=2)

    assert "SetPasswordAccount" in str(exc.value)
    _assert_no_secrets(str(exc.value))
    _assert_no_secrets(caplog.text)


async def test_timeouts_keep_secrets_out_of_logs_and_error_async(
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.DEBUG, logger="WolfTg")
    client = AsyncClient(api_key=API_KEY, session_factory=_AsyncTimingOut)

    with pytest.raises(TimeoutError) as exc:
        await client(_method(), retries=2)

    assert "SetPasswordAccount" in str(exc.value)
    _assert_no_secrets(str(exc.value))
    _assert_no_secrets(caplog.text)


def test_rate_limit_logs_keep_secrets_out(
    sync_factory: SyncFactory, caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    caplog.set_level(logging.DEBUG, logger="WolfTg")
    monkeypatch.setattr("time.sleep", lambda s: None)
    responses = [(420, rate_limited_body(1)), (200, OK_BODY)]
    client = Client(api_key=API_KEY, session_factory=sync_factory(responses))

    # الرد OK_BODY لا يطابق نتيجة SetPasswordAccount؛ المهم هو السجلات قبل التحقق
    with pytest.raises(Exception):  # noqa: B017 -- any failure after the retry is fine here
        client(_method(), retries=2, sleep_threshold=5)

    assert "Rate limited" in caplog.text
    _assert_no_secrets(caplog.text)


async def test_rate_limit_logs_keep_secrets_out_async(
    async_factory: AsyncFactory,
    caplog: pytest.LogCaptureFixture,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    caplog.set_level(logging.DEBUG, logger="WolfTg")

    async def no_sleep(s: Any) -> None:
        return None

    monkeypatch.setattr("asyncio.sleep", no_sleep)
    responses = [(420, rate_limited_body(1)), (200, OK_BODY)]
    client = AsyncClient(api_key=API_KEY, session_factory=async_factory(responses))

    with pytest.raises(Exception):  # noqa: B017 -- any failure after the retry is fine here
        await client(_method(), retries=2, sleep_threshold=5)

    assert "Rate limited" in caplog.text
    _assert_no_secrets(caplog.text)


def test_request_data_repr_hides_headers_and_body() -> None:
    from WolfTg.models import api_config  # noqa: PLC0415 -- keeps the module list above focused

    text = repr(api_config.build_request(API_KEY, _method()))

    assert "SetPasswordAccount" in text
    _assert_no_secrets(text)
