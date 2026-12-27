"""`Session`: the retry and rate-limit loop, and response parsing."""

from __future__ import annotations as _annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any, cast

from pydantic import ValidationError
from http import HTTPStatus

from ..errors import (
    ApiError,
    ApiUnavailable,
    ConnectionFailedError,
    InternalServerError,
    InvalidResponseError,
    ResponseValidationError,
    TooManyRequests,
)
from ..methods import ApiMethod, Response

import asyncio
import json
import logging

if TYPE_CHECKING:
    from pytrove.typings import Number
    from ..methods import ApiType

log = logging.getLogger(__name__)

# By id, not by class: a 500 without a known id may come from a proxy after the request ran.
RETRYABLE_ERROR_IDS = frozenset((InternalServerError.ID, ApiUnavailable.ID))


@dataclass(frozen=True, slots=True)
class RequestData:
    """HTTP request ready to be sent by a session."""

    method: str
    # Kept out of repr: headers hold the API key, and the body may hold a password or code
    headers: dict[str, str] = field(repr=False)
    url: str
    json_data: dict[str, Any] | None = field(default=None, repr=False)


class Session(ABC):
    """Base for transports: subclasses must implement `make_request`.

    Override `start` and `stop` as well if the transport holds resources.
    """

    async def __call__(
        self,
        api_method: ApiMethod[ApiType],
        request_data: RequestData,
        *,
        retries: int,
        timeout: Number | None,
        sleep_threshold: Number,
        retry_delay: Number,
    ) -> ApiType:
        """Send `request_data`, retrying the failures that are known to be safe to repeat.

        Those are rate limits, the API's own internal or unavailable errors, and a connection
        that never opened. A timeout, a dropped connection or an unknown error is not
        retried: the server may already have run the request (a purchase, say).

        Raises:
            ApiError: The API returned an error, still there after the last attempt if it is
                one that is retried.
            TimeoutError: The request timed out.
            ConnectionFailedError: The connection could not be opened.
            ValueError: `retries` is less than 1.
        """
        # Log the method name only: request_data holds the API key and maybe a password
        name = type(api_method).__name__

        for attempt in range(1, retries + 1):
            log.debug("Attempt %d/%d | method=%s", attempt, retries, name)

            try:
                return await self.send(api_method, request_data, timeout=timeout)
            except TooManyRequests as e:
                # May be missing or of another type, which cannot be compared with a number
                wait = getattr(e.parameters, "retry_after", None)
                if (
                    attempt == retries
                    or not isinstance(wait, (int, float))
                    or wait > sleep_threshold
                ):
                    raise

                log.warning(
                    "Retrying | method=%s error=%s wait=%s attempt=%d/%d",
                    name,
                    type(e).__name__,
                    wait,
                    attempt,
                    retries,
                )
                await asyncio.sleep(wait)
            except (InternalServerError, ApiUnavailable, ConnectionFailedError) as e:
                if attempt == retries or (
                    isinstance(e, ApiError) and e.error_id not in RETRYABLE_ERROR_IDS
                ):
                    raise

                log.warning(
                    "Retrying | method=%s error=%s wait=%s attempt=%d/%d",
                    name,
                    type(e).__name__,
                    retry_delay,
                    attempt,
                    retries,
                )
                await asyncio.sleep(retry_delay)

        # Reached only when the loop never ran
        msg = f"retries must be >= 1, got {retries}"
        raise ValueError(msg)

    async def send(
        self,
        api_method: ApiMethod[ApiType],
        request_data: RequestData,
        *,
        timeout: Number | None,
    ) -> ApiType:
        """Send `request_data` once and return the parsed result.

        Raises:
            ApiError: The API returned an error, or a response that cannot be used.
            TimeoutError: The request timed out.
            ConnectionFailedError: The connection could not be opened.
        """
        name = type(api_method).__name__

        try:
            status_code, content = await self.make_request(request_data, timeout=timeout)
        except TimeoutError as e:
            log.warning("Timed out | method=%s timeout=%s", name, timeout)
            msg = f"Request timed out for {name}"
            raise TimeoutError(msg) from e

        response = self._parse_and_validate_response(api_method, name, status_code, content)
        return cast("ApiType", response.result)

    def _parse_and_validate_response(
        self, method: ApiMethod[ApiType], method_name: str, status_code: int, content: str
    ) -> Response[ApiType]:

        try:
            data = json.loads(content)
        except json.JSONDecodeError as e:
            # The status tells an outage (an HTML page with 502/503) from a malformed response
            msg = f"HTTP {status_code}: {e}"
            raise InvalidResponseError(msg, method_name) from e

        try:
            response_type = Response[method.__returning__]
            response = response_type.model_validate(data)
        except ValidationError as e:
            msg = f"HTTP {status_code}: {e}"
            raise ResponseValidationError(msg, method_name) from e

        if HTTPStatus.OK <= status_code <= HTTPStatus.IM_USED and response.ok:
            log.debug("Request succeeded | method=%s status=%d", method_name, status_code)
            return response

        ApiError.raise_it(status_code, response, method_name)

    @abstractmethod
    async def make_request(
        self, request_data: RequestData, *, timeout: Number | None
    ) -> tuple[int, str]:
        """Send `request_data` and return `(status_code, body_text)`.

        `timeout` is in seconds; None waits with no limit.
        """

    async def start(self) -> None:  # noqa: B027 -- optional hook, not every transport needs it
        """Open transport resources (no-op by default)."""

    async def stop(self) -> None:  # noqa: B027 -- optional hook, not every transport needs it
        """Release transport resources (no-op by default)."""


__all__ = (
    "RequestData",
    "Session",
)
