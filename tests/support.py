"""Fakes and canned bodies shared by the test suite (imported as `support`)."""

from __future__ import annotations as _annotations

from collections.abc import Callable
from typing import TYPE_CHECKING, Any, TypeAlias

import importlib.util
import json
import sys

from WolfTg.session import Session

if TYPE_CHECKING:
    from pathlib import Path

    from pytrove.typings import Number

    from WolfTg.session import RequestData

OK_BODY = '{"ok": true, "result": {"balances": {"top_up": 1.0}, "total": 1.0}}'
ERR_BODY = '{"ok": false, "error": {"id": null, "message": "bad"}}'

Responses: TypeAlias = list[tuple[int, str]]


def error_body(error_id: str, parameters: dict[str, Any] | None = None) -> str:
    error = {"id": error_id, "message": "boom", "parameters": parameters}
    return json.dumps({"ok": False, "error": error})


def rate_limited_body(retry_after: float | str) -> str:
    return error_body("TOO_MANY_REQUESTS", {"retry_after": retry_after})


class FakeSession(Session):
    """Session that replays canned (status, body) pairs instead of hitting the network."""

    def __init__(self, responses: Responses | None = None) -> None:
        self._responses = list(responses or [(200, OK_BODY)])
        self.calls = 0

    async def make_request(
        self, request_data: RequestData, *, timeout: Number | None
    ) -> tuple[int, str]:
        self.calls += 1
        self.last_request = request_data
        # repeat the final response once exhausted
        return self._responses.pop(0) if len(self._responses) > 1 else self._responses[0]


class TimingOutSession(FakeSession):
    """Session whose every request times out; still counts `calls`."""

    async def make_request(
        self, request_data: RequestData, *, timeout: Number | None
    ) -> tuple[int, str]:
        self.calls += 1
        raise TimeoutError


def load_module(path: Path, name: str) -> Any:
    """Import the script at `path` as module `name` (the generators are scripts, not a package)."""
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


# make(responses=None) -> session_factory accepted by Client
SessionFactory: TypeAlias = Callable[..., Callable[[], FakeSession]]
