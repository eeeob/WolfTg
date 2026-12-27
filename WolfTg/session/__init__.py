"""Sessions: the retrying base `Session` and the default `aiohttp` transport."""

from .session import RequestData, Session
from .aiohttp import AiohttpSession


__all__ = (
    "RequestData",
    "Session",
    "AiohttpSession",
)
