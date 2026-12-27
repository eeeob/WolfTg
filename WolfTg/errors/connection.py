"""The error of a request that never reached the API."""

from __future__ import annotations as _annotations


class ConnectionFailedError(ConnectionError):
    """The connection could not be opened (refused, DNS, no network), so nothing was sent."""


__all__ = ("ConnectionFailedError",)
