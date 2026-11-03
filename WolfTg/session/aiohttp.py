"""`AiohttpSession`: the default async transport, built on `aiohttp`."""

from __future__ import annotations as _annotations

from typing import TYPE_CHECKING, Any, TypedDict

from aiohttp import ClientSession, TCPConnector, ClientTimeout

from .session import Session


import asyncio

if TYPE_CHECKING:
    from pytrove.typings import Number
    from ..models import RequestData


class _ConnectorInit(TypedDict):
    limit: int
    limit_per_host: int
    ttl_dns_cache: Number | None
    loop: asyncio.AbstractEventLoop | None


class AiohttpSession(Session):
    """Async session that sends requests through a pooled `aiohttp.ClientSession`."""

    def __init__(
        self,
        *args: Any,
        limit: int = 100,
        limit_per_host: int = 0,
        ttl_dns_cache: Number | None = 3600,
        loop: asyncio.AbstractEventLoop | None = None,
        **kw: Any,
    ) -> None:
        """Store the `TCPConnector` options; `args`/`kw` go to `Session`."""
        super().__init__(*args, **kw)

        self._timeout = ClientTimeout(total=float(self.timeout))
        self._session: ClientSession | None = None
        self._connector_init: _ConnectorInit = {
            "limit": limit,
            "limit_per_host": limit_per_host,
            "ttl_dns_cache": ttl_dns_cache,
            "loop": loop,
        }

    async def make_request(
        self, request_data: RequestData, *, timeout: Number | None = None
    ) -> tuple[int, str]:
        """Send `request_data` and return the status code and body text.

        Raises:
            RuntimeError: `start()` has not been called.
            TimeoutError: The request timed out.
        """
        if self._session is None or self._session.closed:
            msg = "Session is not started. Call start() first."
            raise RuntimeError(msg)

        # timeout=None عند aiohttp يعني "بلا حد"، فنمرّر الافتراضي صراحةً
        client_timeout = (
            ClientTimeout(total=float(timeout)) if timeout is not None else self._timeout
        )

        # On Python < 3.11 asyncio.TimeoutError is its own class rather than an
        # alias of the builtin, so aiohttp's timeouts would slip past the base
        # session's `except TimeoutError` -- translate them.
        try:
            async with self._session.request(
                request_data.method,
                request_data.url,
                headers=request_data.headers,
                json=request_data.json_data,
                timeout=client_timeout,
            ) as resp:
                return resp.status, await resp.text()
        except asyncio.TimeoutError as e:
            if isinstance(e, TimeoutError):
                raise
            raise TimeoutError(str(e)) from e

    async def start(self) -> None:
        """Create the `ClientSession` if it is not open yet."""
        if self._session is None or self._session.closed:
            self._session = ClientSession(
                # aiohttp types ttl_dns_cache as `int`, but a float (our `Number`) works the same.
                connector=TCPConnector(**self._connector_init),  # ty: ignore[invalid-argument-type]
                timeout=self._timeout,
                raise_for_status=False,
            )

    async def stop(self) -> None:
        """Close the `ClientSession` if it is open."""
        if self._session and not self._session.closed:
            await self._session.close()
            await asyncio.sleep(0.25)  # graceful SSL shutdown
