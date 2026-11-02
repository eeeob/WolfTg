"""Fixtures shared by every test folder; the helpers they build live in `support`."""

from __future__ import annotations as _annotations

from typing import TYPE_CHECKING, Any

import pytest

from support import FakeSession

if TYPE_CHECKING:
    from collections.abc import Callable

    from support import Responses, SessionFactory


@pytest.fixture
def session_factory() -> SessionFactory:
    """Build a session_factory yielding a FakeSession with given responses/kwargs."""

    def make(responses: Responses | None = None, **session_kw: Any) -> Callable[..., FakeSession]:
        return lambda client, **kw: FakeSession(client, responses=responses, **{**session_kw, **kw})

    return make
