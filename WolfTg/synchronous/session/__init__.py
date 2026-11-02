"""Synchronous sessions: the retrying base `Session` and the `requests` transport."""

from typing import TYPE_CHECKING

from .session import Session

if TYPE_CHECKING:
    from .requests import RequestsSession
else:
    try:
        from .requests import RequestsSession
    except ImportError as exc:
        from .._missing import is_missing_requests

        # الـ transport وحده يحتاج requests؛ Session الأساسي يعمل بدونه
        if not is_missing_requests(exc):
            raise
        from .._missing import RequestsSession


__all__ = (
    "Session",
    "RequestsSession",
)
