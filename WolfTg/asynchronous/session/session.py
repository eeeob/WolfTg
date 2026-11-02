"""`AsyncIoSession`: the asyncio retry loop shared by async transports."""

from __future__ import annotations as _annotations

from typing import TYPE_CHECKING, Any, cast

from ...errors import TooManyRequests
from ...base_session import BaseSession

from pytrove import to_thread

import asyncio
import logging

if TYPE_CHECKING:
    from pytrove.typings import Number
    from ...methods import ApiMethod, Response
    from ...types import ApiType
    from ..client import AsyncClient


log = logging.getLogger(__name__)


class AsyncIoSession(BaseSession["AsyncClient"]):
    """Base for async transports; subclasses implement `make_request`."""

    client: AsyncClient

    if TYPE_CHECKING:

        async def check_response(
            self, method: ApiMethod[ApiType], status_code: int, content: str
        ) -> Response[ApiType]:
            """Parse and validate a raw response in a worker thread."""
    else:

        async def check_response(self, *args: Any, **kw: Any) -> Response[Any]:
            """Parse and validate a raw response in a worker thread."""
            return await to_thread(self._parse_and_validate_response, *args, log_exc=False, **kw)

    async def __call__(
        self,
        api_method: ApiMethod[ApiType],
        retries: int | None = None,
        timeout: Number | None = None,
        sleep_threshold: Number | None = None,
    ) -> ApiType:
        """Send `api_method`, retrying on timeouts and short rate limits.

        Raises:
            TooManyRequests: The server asked to wait longer than `sleep_threshold`.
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
                status_code, content = await self.make_request(req_data, timeout=timeout)
            except TimeoutError:
                log.warning(
                    "Attempt %d/%d timed out | method=%s timeout=%s", i, retries, name, timeout
                )
                continue

            try:
                response = await self.check_response(api_method, status_code, content)
                return cast("ApiType", response.result)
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
                await asyncio.sleep(retry_after)

        msg = f"Failed after {retries} retries for {name}"
        raise TimeoutError(msg)

    async def start(self) -> None:
        """Open transport resources (no-op by default)."""

    async def stop(self) -> None:
        """Release transport resources (no-op by default)."""
