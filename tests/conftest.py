"""Fixtures shared by every test folder; the helpers they build live in `support`."""

from __future__ import annotations as _annotations

from functools import partial
from typing import TYPE_CHECKING

import pytest

from support import FakeSession

if TYPE_CHECKING:
    from collections.abc import Callable

    from support import Responses, SessionFactory


@pytest.fixture
def session_factory() -> SessionFactory:
    """Build a session_factory yielding a FakeSession with the given responses."""

    def make(responses: Responses | None = None) -> Callable[[], FakeSession]:
        return partial(FakeSession, responses)

    return make
