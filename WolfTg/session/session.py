"""`Session`: the retry and rate-limit loop, request building and response parsing."""

from __future__ import annotations as _annotations

from typing import TYPE_CHECKING, cast

from pydantic import ValidationError
from http import HTTPStatus

from pytrove import to_thread

from ..errors import ApiError, InvalidResponseError, ResponseValidationError, TooManyRequests
from ..methods import ApiMethod, Response

import asyncio
import json
import logging

if TYPE_CHECKING:
    from pytrove.typings import Number
    from ..client import Client
    from ..models import RequestData
    from ..types import ApiType

log = logging.getLogger(__name__)


class Session:
    """Base for transports: subclasses implement `make_request`, `start` and `stop`."""

    RETRIES = 1
    TIMEOUT = 60
    SLEEP_THRESHOLD = 60

    def __init__(
        self,
        client: Client,
        retries: int = RETRIES,
        timeout: Number = TIMEOUT,
        sleep_threshold: Number = SLEEP_THRESHOLD,
    ) -> None:
        """Bind the session to `client` and set its default call settings."""
        self.client = client

        self.retries = retries
        self.timeout = timeout
        self.sleep_threshold = sleep_threshold

    async def __call__(
        self,
        api_method: ApiMethod[ApiType],
        retries: int | None = None,
        timeout: Number | None = None,
        sleep_threshold: Number | None = None,
    ) -> ApiType:
        """Send `api_method`, retrying only on short rate limits.

        A timeout is not retried: the server may already have run the request
        (a purchase, say), so sending it again could repeat it.

        Raises:
            TooManyRequests: The server asked to wait longer than `sleep_threshold`,
                gave no numeric wait, or was still limiting after the last attempt.
            TimeoutError: The request timed out.
        """
        retries, sleep_threshold, req_data = self._resolve_call_params(
            api_method, retries, sleep_threshold
        )
        # اسم الـ method فقط: req_data يحمل الـ API key وقد يحمل password
        name = type(api_method).__name__

        i = 0
        while True:
            i += 1
            log.debug("Attempt %d/%d | method=%s", i, retries, name)

            try:
                status_code, content = await self.make_request(req_data, timeout=timeout)
            except TimeoutError as e:
                log.warning("Timed out | method=%s timeout=%s", name, timeout)
                msg = f"Request timed out for {name}"
                raise TimeoutError(msg) from e

            try:
                response = await self.check_response(api_method, status_code, content)
                return cast("ApiType", response.result)
            except TooManyRequests as e:
                retry_after = e.value

                # قيمة غير رقمية (مثل "30") لا تُقارن بالرقم، فنرفع الخطأ كما هو
                if (
                    not isinstance(retry_after, (int, float))
                    or retry_after > sleep_threshold
                    or i >= retries
                ):
                    raise

                log.warning(
                    "Rate limited, sleeping | method=%s retry_after=%s attempt=%d/%d",
                    name,
                    retry_after,
                    i,
                    retries,
                )
                await asyncio.sleep(retry_after)

    async def check_response(
        self, method: ApiMethod[ApiType], status_code: int, content: str
    ) -> Response[ApiType]:
        """Parse and validate a raw response in a worker thread."""
        return await to_thread(
            self._parse_and_validate_response, method, status_code, content, log_exc=False
        )

    def _resolve_call_params(
        self,
        api_method: ApiMethod,
        retries: int | None,
        sleep_threshold: Number | None,
    ) -> tuple[int, Number, RequestData]:

        if retries is None:
            retries = self.retries

        if sleep_threshold is None:
            sleep_threshold = self.sleep_threshold

        # Reject a nonsense value instead of silently treating it as 1.
        if retries < 1:
            msg = f"retries must be >= 1, got {retries}"
            raise ValueError(msg)

        req_data = self.client.config.build_request(self.client.api_key, api_method)

        return retries, sleep_threshold, req_data

    def _parse_and_validate_response(
        self, method: ApiMethod[ApiType], status_code: int, content: str
    ) -> Response[ApiType]:

        method_name = type(method).__name__

        try:
            data = json.loads(content)
        except json.JSONDecodeError as e:
            raise InvalidResponseError(e, method_name) from e

        try:
            response_type = Response[method.__returning__]
            response = response_type.model_validate(data)
        except ValidationError as e:
            raise ResponseValidationError(e, method_name) from e

        if HTTPStatus.OK <= status_code <= HTTPStatus.IM_USED and response.ok:
            log.debug("Request succeeded | method=%s status=%d", method_name, status_code)
            return response

        ApiError.raise_it(status_code, response, method_name)

    async def make_request(
        self, request_data: RequestData, *, timeout: Number | None = None
    ) -> tuple[int, str]:
        """Send `request_data` and return `(status_code, body_text)`."""
        raise NotImplementedError

    async def start(self) -> None:
        """Open transport resources (no-op by default)."""

    async def stop(self) -> None:
        """Release transport resources (no-op by default)."""


__all__ = ("Session",)
