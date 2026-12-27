"""Async Python SDK for the WolfTg API."""

__version__ = "0.2.1"

from .client import Client
from . import errors, methods

__all__ = (
    "Client",
    "errors",
    "methods",
)
