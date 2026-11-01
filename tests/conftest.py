from __future__ import annotations as _annotations

from collections.abc import Callable
from typing import TYPE_CHECKING, Any, TypeAlias

import pytest

from WolfTg.synchronous.session.session import Session
from WolfTg.asynchronous.session.session import AsyncIoSession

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


@pytest.fixture
def sync_factory() -> SyncFactory:
    """Build a session_factory yielding a FakeSession with given responses/kwargs."""

    def make(responses: Responses | None = None, **session_kw: Any) -> Callable[..., FakeSession]:
        return lambda client, **kw: FakeSession(client, responses=responses, **{**session_kw, **kw})

    return make


@pytest.fixture
def async_factory() -> AsyncFactory:
    def make(
        responses: Responses | None = None, **session_kw: Any
    ) -> Callable[..., FakeAsyncSession]:
        return lambda client, **kw: FakeAsyncSession(
            client, responses=responses, **{**session_kw, **kw}
        )

    return make
