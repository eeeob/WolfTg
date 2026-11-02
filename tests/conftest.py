"""Fixtures shared by every test folder; the helpers they build live in `support`."""

from __future__ import annotations as _annotations

from typing import TYPE_CHECKING, Any

import pytest

from support import FakeAsyncSession, FakeSession

if TYPE_CHECKING:
    from collections.abc import Callable

    from support import AsyncFactory, Responses, SyncFactory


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
