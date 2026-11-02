"""RequestsSession: options passed to requests, timeout translation, and lifecycle.

These exercise the real transport class (not the fake sessions used elsewhere),
because the retry loop keys on the builtin TimeoutError and requests raises its own.
"""

from __future__ import annotations as _annotations

from typing import Any, NoReturn, cast

import pytest

pytest.importorskip("requests", reason="needs the sync extra (requests)")

import requests
from requests.adapters import HTTPAdapter

from WolfTg import Client
from WolfTg.methods import GetBalance
from WolfTg.models import RequestData
from WolfTg.synchronous.session.requests import RequestsSession

REQUEST = RequestData(method="GET", headers={"X-API-Key": "K"}, url="https://example.invalid/x")
BODY = '{"ok": true, "result": {"balances": {}, "total": 0}}'


class _RecordingHttpSession:
    closed = False

    def __init__(self) -> None:
        self.seen: list[dict[str, Any]] = []

    def request(self, method: str, url: str, **kwargs: Any) -> _Resp:
        self.seen.append(kwargs)
        return _Resp()


class _Resp:
    status_code = 200
    text = BODY


class _RaisingHttpSession:
    """Stands in for requests.Session and always raises `exc`."""

    def __init__(self, exc: Exception) -> None:
        self._exc = exc
        self.calls = 0

    def request(self, *args: Any, **kwargs: Any) -> NoReturn:
        self.calls += 1
        raise self._exc


# --- options -------------------------------------------------------------


def test_requests_uses_session_timeout_by_default() -> None:
    session = RequestsSession(None, timeout=42)
    http = _RecordingHttpSession()
    # duck-typed stand-in for requests.Session
    session._session = cast("requests.Session", http)

    session.make_request(REQUEST)

    assert http.seen[0]["timeout"] == 42


def test_requests_per_call_timeout_overrides_session_default() -> None:
    session = RequestsSession(None, timeout=42)
    http = _RecordingHttpSession()
    session._session = cast("requests.Session", http)

    session.make_request(REQUEST, timeout=5)

    assert http.seen[0]["timeout"] == 5


def test_requests_pool_options_reach_the_adapter() -> None:
    session = RequestsSession(None, pool_connections=3, pool_maxsize=9)

    assert session._adapter_init == {"pool_connections": 3, "pool_maxsize": 9}

    session.start()
    try:
        assert session._session is not None
        adapter = session._session.get_adapter("https://example.invalid")
        assert isinstance(adapter, HTTPAdapter)
        assert adapter._pool_connections == 3
        assert adapter._pool_maxsize == 9
    finally:
        session.stop()


def test_client_forwards_transport_kwargs_end_to_end() -> None:
    client = Client(
        api_key="K",
        session_kwargs={"timeout": 11, "pool_maxsize": 4},
    )

    assert isinstance(client.session, RequestsSession)
    assert client.session.timeout == 11
    assert client.session._adapter_init["pool_maxsize"] == 4


# --- timeouts ------------------------------------------------------------


@pytest.mark.parametrize(
    "exc",
    [
        requests.exceptions.Timeout("t"),
        requests.exceptions.ConnectTimeout("t"),
        requests.exceptions.ReadTimeout("t"),
    ],
)
def test_requests_timeouts_are_translated_to_builtin_timeout_error(exc: Exception) -> None:
    """requests' Timeout is an OSError, not a builtin TimeoutError.

    Without translation the retry loop's `except TimeoutError` misses it and
    the error escapes on the first attempt.
    """

    http = _RaisingHttpSession(exc)

    class Fixed(RequestsSession):
        def start(self) -> None:
            self._session = cast("requests.Session", http)

    client = Client(api_key="K", session_factory=lambda c, **kw: Fixed(c, retries=3, **kw))
    client.start()

    with pytest.raises(TimeoutError):
        client(GetBalance())

    # all three attempts must have been made, not just one
    assert http.calls == 3


def test_requests_non_timeout_errors_still_propagate() -> None:
    """Only timeouts are translated; other transport errors must not be retried."""

    http = _RaisingHttpSession(requests.exceptions.SSLError("bad cert"))

    class Fixed(RequestsSession):
        def start(self) -> None:
            self._session = cast("requests.Session", http)

    client = Client(api_key="K", session_factory=lambda c, **kw: Fixed(c, retries=3, **kw))
    client.start()

    with pytest.raises(requests.exceptions.SSLError):
        client(GetBalance())

    assert http.calls == 1


# --- lifecycle -----------------------------------------------------------


def test_requests_transport_requires_start() -> None:
    client = Client(api_key="K")

    with pytest.raises(RuntimeError, match="not started"):
        client(GetBalance())


def test_requests_transport_start_is_idempotent() -> None:
    session = RequestsSession(None)

    session.start()
    first = session._session
    session.start()

    assert session._session is first

    session.stop()
    assert session._session is None
