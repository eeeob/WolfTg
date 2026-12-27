"""Base `ApiError` and the dispatch from an API error response to its exception class."""

from __future__ import annotations as _annotations

from typing import Any, ClassVar, TYPE_CHECKING

from pydantic import ValidationError

from ..methods import ApiObject
from . import exceptions

import sys

if sys.version_info >= (3, 11):
    from typing import Never
else:
    from typing_extensions import Never

if TYPE_CHECKING:
    from ..methods import Response


class ApiError(Exception):
    """Base class for errors returned by the WolfTg API.

    Attributes:
        message: The API's text; it can change, so decide by the class or `error_id`.
        error_id: The id the API sent, or None for a general error.
        parameters: The values of the error, typed per class (`PARAMETERS_TYPE`).
    """

    ID: ClassVar[str | None] = None
    CODE: ClassVar[int | None] = None
    NAME: ClassVar[str | None] = None
    PARAMETERS_TYPE: ClassVar[type[ApiObject]] = ApiObject

    # Any here; each generated class narrows it
    parameters: Any

    def __init__(
        self,
        message: str,
        method_name: str | None = None,
        *,
        error_id: str | None = None,
        parameters: Any = None,
    ) -> None:
        """Store what the API reported and build the error text.

        Args:
            message: The API's description of the error.
            method_name: Name of the API method that caused the error.
            error_id: The error id the API sent.
            parameters: The raw values of the error.
        """
        super().__init__(
            "WolfTg says: [{} {}] - {}{}".format(
                self.CODE,
                error_id or self.NAME,
                message,
                f' (caused by "{method_name}")' if method_name else "",
            )
        )
        self.message = message
        self.error_id = error_id

        values = parameters if isinstance(parameters, dict) else {}
        try:
            self.parameters = self.PARAMETERS_TYPE.model_validate(values)
        except ValidationError:
            # Unexpected values are kept as they are, so they never hide the original error
            self.parameters = self.PARAMETERS_TYPE.model_construct(**values)

    @staticmethod
    def raise_it(status_code: int, response: Response, method_name: str | None = None) -> Never:
        """Raise the exception class registered for `status_code` and the response's error id.

        Falls back to the status code's general exception for an unknown id, and to
        `UnknownError` for an unknown status code.

        Raises:
            ApiError: Always; the subclass matching the error.
        """
        error = response.error
        error_id = error.id if error else None
        message = error.message if error else "No error details in the response"
        class_by_id = exceptions.EXCEPTIONS.get(status_code)

        if class_by_id is None:
            error_cls, message = UnknownError, f"HTTP {status_code}: {message}"
        else:
            error_cls = class_by_id.get(error_id, class_by_id[None])

        raise error_cls(
            message,
            method_name,
            error_id=error_id,
            parameters=error.parameters if error else None,
        )


class UnknownError(ApiError):
    """Unexpected error: an unknown status code, or an unusable response (see subclasses)."""

    CODE = 520
    NAME = "Unknown error"


class InvalidResponseError(UnknownError):
    """The API response body is not valid JSON."""

    NAME = "Invalid Response"


class ResponseValidationError(UnknownError):
    """The API response does not match the expected response model."""

    NAME = "Response Validation Error"


__all__ = (
    "ApiError",
    "UnknownError",
    "InvalidResponseError",
    "ResponseValidationError",
)
