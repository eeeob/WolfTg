"""Synchronous sessions: the retrying base `Session` and the `requests` transport."""

from .session import Session
from .requests import RequestsSession


__all__ = (
    "Session",
    "RequestsSession",
)
