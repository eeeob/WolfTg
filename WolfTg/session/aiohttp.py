"""`AiohttpSession`: the default async transport, built on `aiohttp`."""

from __future__ import annotations as _annotations

from typing import TYPE_CHECKING, TypedDict

from aiohttp import (
    ClientConnectionError,
    ClientConnectorError,
    ClientOSError,
    ClientSession,
    ClientTimeout,
    ServerDisconnectedError,
    TCPConnector,
)

from ..errors import ConnectionFailedError
from .session import Session


import asyncio

if TYPE_CHECKING:
    from aiohttp import ClientHandlerType, ClientRequest, ClientResponse
    from pytrove.typings import Number
    from .session import RequestData


class _ConnectorInit(TypedDict):
    limit: int
    limit_per_host: int
    ttl_dns_cache: Number | None
    loop: asyncio.AbstractEventLoop | None


async def _send_once(request: ClientRequest, handler: ClientHandlerType) -> ClientResponse:
    """Middleware that stops aiohttp from sending a request again when its connection drops."""
    # aiohttp resends a GET by itself on these two errors only, and buying is a GET here
    try:
        return await handler(request)
    except ClientConnectorError:
        raise  # never opened; make_request turns it into ConnectionFailedError
    except (ClientOSError, ServerDisconnectedError) as e:
        raise ClientConnectionError(str(e)) from e


class AiohttpSession(Session):
    """Async session that sends requests through a pooled `aiohttp.ClientSession`."""

    def __init__(
        self,
        *,
        limit: int = 100,
        limit_per_host: int = 0,
        ttl_dns_cache: Number | None = 3600,
        loop: asyncio.AbstractEventLoop | None = None,
    ) -> None:
        """Store the `TCPConnector` options."""
        self._session: ClientSession | None = None
        self._connector_init: _ConnectorInit = {
            "limit": limit,
            "limit_per_host": limit_per_host,
            "ttl_dns_cache": ttl_dns_cache,
            "loop": loop,
        }

    async def make_request(
        self, request_data: RequestData, *, timeout: Number | None
    ) -> tuple[int, str]:
        """Send `request_data` and return the status code and body text.

        Raises:
            RuntimeError: `start()` has not been called.
            TimeoutError: The request timed out.
            ConnectionFailedError: The connection could not be opened.
        """
        if self._session is None or self._session.closed:
            msg = "Session is not started. Call start() first."
            raise RuntimeError(msg)

        client_timeout = ClientTimeout(total=timeout)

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
        except ClientConnectorError as e:
            raise ConnectionFailedError(str(e)) from e

    async def start(self) -> None:
        """Create the `ClientSession` if it is not open yet."""
        if self._session is None or self._session.closed:
            self._session = ClientSession(
                # aiohttp types ttl_dns_cache as `int`, but a float (our `Number`) works the same.
                connector=TCPConnector(**self._connector_init),  # ty: ignore[invalid-argument-type]
                raise_for_status=False,
                middlewares=(_send_once,),
            )

    async def stop(self) -> None:
        """Close the `ClientSession` if it is open."""
        if self._session and not self._session.closed:
            await self._session.close()
            await asyncio.sleep(0.25)  # graceful SSL shutdown
