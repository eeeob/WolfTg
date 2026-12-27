"""Base classes for API methods, their results and the response envelope."""

from __future__ import annotations as _annotations

from abc import ABC, abstractmethod
from typing import ClassVar, Generic, Any, TypeVar, TYPE_CHECKING
from pydantic import BaseModel, ConfigDict, JsonValue, model_validator

import sys

if sys.version_info >= (3, 11):
    from typing import Self
else:
    from typing_extensions import Self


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


class ResponseError(BaseModel):
    """What the API reports about a failed request; `id` is None for a general error."""

    id: str | None
    message: str
    parameters: JsonValue = None


class Response(BaseModel, Generic[ApiType]):
    """API response envelope: `result` on success, `error` on failure."""

    ok: bool
    result: ApiType | None = None
    error: ResponseError | None = None

    @model_validator(mode="after")
    def check_error(self) -> Self:
        """Require `error` on a failed response."""
        if not self.ok and self.error is None:
            msg = "Failed response must have an error"
            raise ValueError(msg)

        return self


class ApiMethod(BaseModel, ABC, Generic[ApiType]):
    """Base class for API methods; call one with a client to get its `ApiType` result."""

    model_config = ConfigDict(
        extra="allow",
        use_enum_values=True,
        populate_by_name=True,
        arbitrary_types_allowed=True,
    )

    if TYPE_CHECKING:
        __returning__: ClassVar[type[Any]]
        __request_method__: ClassVar[str]
        __request_path__: ClassVar[str]
    else:

        @property
        @abstractmethod
        def __returning__(self) -> type[ApiType]:
            """Result type the API returns for this method."""

        @property
        @abstractmethod
        def __request_method__(self) -> str:
            """HTTP method used to call this API method."""

        @property
        @abstractmethod
        def __request_path__(self) -> str:
            """Path of this API method, after the API's base URL."""


__all__ = (
    "ApiType",
    "ApiObject",
    "Response",
    "ApiMethod",
)
