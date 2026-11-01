"""Base class for API result objects and the `ApiType` type variable."""

from __future__ import annotations as _annotations

from typing import TypeVar
from pydantic import BaseModel, ConfigDict

ApiType = TypeVar("ApiType")


class ApiObject(BaseModel):
    """Base class for immutable objects returned by the API."""

    model_config = ConfigDict(
        extra="allow",
        validate_assignment=True,
        frozen=True,
        arbitrary_types_allowed=True,
        defer_build=True,
    )


__all__ = (
    "ApiType",
    "ApiObject",
)
