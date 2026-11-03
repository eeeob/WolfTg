"""Base `ApiError` and the dispatch from an API error response to its exception class."""

from __future__ import annotations as _annotations

from typing import Any, ClassVar, TYPE_CHECKING

from .exceptions.all import exceptions as exceptions_dict
from . import exceptions

import sys

if sys.version_info >= (3, 11):
    from typing import Never
else:
    from typing_extensions import Never

if TYPE_CHECKING:
    from ..methods import Response


class ApiError(Exception):
    """Base class for errors returned by the WolfTg API."""

    ID = None
    CODE = None
    NAME = None
    MESSAGE = "{value}"

    STORE_VALUE: ClassVar[bool] = True

    def __init__(
        self,
        value: Any | None = None,
        method_name: str | None = None,
    ) -> None:
        """Build the error message from the class metadata and the API value.

        Args:
            value: Value reported by the API, formatted into `MESSAGE`.
            method_name: Name of the API method that caused the error.
        """
        text = value
        if self.STORE_VALUE:
            try:
                text = self.MESSAGE.format(value=value)
            except (KeyError, IndexError, TypeError):
                # value بشكل غير متوقع (مثل null بدل dict): لا نُسقط الخطأ الأصلي
                text = f"{self.MESSAGE} (value={value!r})"

        super().__init__(
            "WolfTg says: [{} {}] - {} {}".format(
                self.CODE,
                self.ID or self.NAME,
                text,
                f'(caused by "{method_name}")' if method_name else "",
            )
        )

        self.value = value if self.STORE_VALUE else None

    @staticmethod
    def raise_it(error_code: int, response: Response, method_name: str | None = None) -> Never:
        """Raise the exception class registered for `error_code` and the response `error_id`.

        Falls back to the status code's generic exception for an unknown `error_id`,
        and to `UnknownError` for an unknown status code.

        Raises:
            ApiError: Always; the subclass matching the error.
        """
        error_message = response.message

        if error_code not in exceptions_dict:
            raise UnknownError(
                value=f"[{error_code} {error_message}]",
                method_name=method_name,
            )

        error_id = response.error_id

        if error_id not in exceptions_dict[error_code]:
            raise getattr(exceptions, exceptions_dict[error_code]["_"])(
                value=f"[{error_code} {error_message}]", method_name=method_name
            )

        error_cls = getattr(exceptions, exceptions_dict[error_code][error_id])

        raise error_cls(
            value=response.error_value if error_cls.STORE_VALUE else error_message,
            method_name=method_name,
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
