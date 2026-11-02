"""Fakes and canned bodies shared by the test suite (imported as `support`)."""

from __future__ import annotations as _annotations

import importlib.util
from collections.abc import Callable
from typing import TYPE_CHECKING, Any, TypeAlias

import pytest

from WolfTg.synchronous.session.session import Session
from WolfTg.asynchronous.session.session import AsyncIoSession

# The sync client needs the `sync` extra; its tests skip without it (`make test-minimal`).
HAS_REQUESTS = importlib.util.find_spec("requests") is not None
needs_sync = pytest.mark.skipif(not HAS_REQUESTS, reason="needs the sync extra (requests)")

if TYPE_CHECKING:
    from pytrove.typings import Number

    from WolfTg.models import RequestData

OK_BODY = '{"ok": true, "result": {"balances": {"buy": 1.0}, "total": 1.0}}'
ERR_BODY = '{"ok": false, "error_id": "INVALID_SECTION", "message": "bad", "error_value": "x"}'

Responses: TypeAlias = list[tuple[int, str]]


def rate_limited_body(error_value: int | str) -> str:
    return (
        '{"ok": false, "error_id": "TOO_MANY_REQUESTS", '
        f'"message": "slow down", "error_value": {error_value}}}'
    )


class FakeSession(Session):
    """Sync session that replays canned (status, body) pairs."""

    def __init__(self, *args: Any, responses: Responses | None = None, **kw: Any) -> None:
        super().__init__(*args, **kw)
        self._responses = list(responses or [(200, OK_BODY)])
        self.calls = 0

    def make_request(
        self, request_data: RequestData, *, timeout: Number | None = None
    ) -> tuple[int, str]:
        self.calls += 1
        self.last_request = request_data
        # repeat the final response once exhausted
        return self._responses.pop(0) if len(self._responses) > 1 else self._responses[0]


class FakeAsyncSession(AsyncIoSession):
    """Async twin of FakeSession."""

    def __init__(self, *args: Any, responses: Responses | None = None, **kw: Any) -> None:
        super().__init__(*args, **kw)
        self._responses = list(responses or [(200, OK_BODY)])
        self.calls = 0

    async def make_request(
        self, request_data: RequestData, *, timeout: Number | None = None
    ) -> tuple[int, str]:
        self.calls += 1
        self.last_request = request_data
        return self._responses.pop(0) if len(self._responses) > 1 else self._responses[0]


# make(responses=None, **session_kw) -> session_factory accepted by Client / AsyncClient
SyncFactory: TypeAlias = Callable[..., Callable[..., FakeSession]]
AsyncFactory: TypeAlias = Callable[..., Callable[..., FakeAsyncSession]]
