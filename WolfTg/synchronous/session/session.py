"""Base synchronous session with the retry and rate-limit loop."""

from __future__ import annotations as _annotations

from typing import TYPE_CHECKING, cast

from ...errors import TooManyRequests
from ...base_session import BaseSession

import time
import logging

if TYPE_CHECKING:
    from ...methods import ApiMethod
    from pytrove.typings import Number
    from ...types import ApiType
    from ..client import Client  # noqa: F401 -- used only by the string base BaseSession["Client"]


log = logging.getLogger(__name__)


class Session(BaseSession["Client"]):
    """Base synchronous session; subclasses implement `make_request` and the lifecycle."""

    check_response = BaseSession._parse_and_validate_response

    def __call__(
        self,
        api_method: ApiMethod[ApiType],
        retries: int | None = None,
        timeout: Number | None = None,
        sleep_threshold: Number | None = None,
    ) -> ApiType:
        """Send `api_method`, retrying on timeouts and short rate limits.

        Raises:
            ApiError: The API returned an error, including `TooManyRequests` whose wait
                exceeds `sleep_threshold`.
            TimeoutError: Every attempt timed out.
        """
        retries, sleep_threshold, req_data = self._resolve_call_params(
            api_method, retries, sleep_threshold
        )
        # اسم الـ method فقط: req_data يحمل الـ API key وقد يحمل password
        name = type(api_method).__name__

        for i in range(1, retries + 1):
            log.debug("Attempt %d/%d | method=%s", i, retries, name)

            try:
                status_code, content = self.make_request(req_data, timeout=timeout)
            except TimeoutError:
                log.warning(
                    "Attempt %d/%d timed out | method=%s timeout=%s", i, retries, name, timeout
                )
                continue

            try:
                return cast("ApiType", self.check_response(api_method, status_code, content).result)
            except TooManyRequests as e:
                retry_after = e.value

                if retry_after is None or retry_after > sleep_threshold:
                    raise

                log.warning(
                    "Rate limited, sleeping | method=%s retry_after=%s attempt=%d/%d",
                    name,
                    retry_after,
                    i,
                    retries,
                )
                time.sleep(retry_after)

        msg = f"Failed after {retries} retries for {name}"
        raise TimeoutError(msg)

    def start(self) -> None:
        """Start the session; the base session needs no setup."""

    def stop(self) -> None:
        """Stop the session; the base session holds no resources."""
