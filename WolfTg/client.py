"""`Client`: the asyncio entry point to the WolfTg API."""

from __future__ import annotations as _annotations

from types import EllipsisType
from typing import TYPE_CHECKING, cast

from .session import AiohttpSession, RequestData, Session

import sys

if TYPE_CHECKING:
    from collections.abc import Callable
    from typing import Literal

    from pytrove.typings import Number
    from .methods import ApiMethod, ApiType

if sys.version_info >= (3, 11):
    from typing import Self
else:
    from typing_extensions import Self


API_KEY_HEADER = "X-API-Key"


class Client:
    """WolfTg API client; await it with an `ApiMethod` to send a request.

    Use it as `async with Client(api_key=...) as client:` so the session is started
    and closed; from synchronous code, wrap the calls in `asyncio.run(...)`.
    """

    def __init__(
        self,
        api_key: str,
        session_factory: Callable[[], Session] = AiohttpSession,
        *,
        base_url: str = "https://wolf-tg.com/api",
        retries: int = 1,
        timeout: Number | None = 60,
        sleep_threshold: Number = 60,
        retry_delay: Number = 5,
    ) -> None:
        """Create the client and its session.

        Args:
            api_key: The WolfTg API key.
            session_factory: The session class. To set its own options, wrap it in
                `functools.partial`: `partial(AiohttpSession, limit=50)`.
            base_url: Address of the API, without the path of a method.
            retries: Attempts per request in total, shared by every error that is retried;
                the default of 1 never retries.
            timeout: Seconds one attempt may take. None waits with no limit, so a request the
                server never answers never ends.
            sleep_threshold: Longest rate-limit wait to sleep through; a longer one
                raises `TooManyRequests` at once.
            retry_delay: Seconds to wait before retrying an internal or unavailable API error,
                or a connection that could not be opened.
        """
        self.base_url = base_url
        self.retries = retries
        self.timeout = timeout
        self.sleep_threshold = sleep_threshold
        self.retry_delay = retry_delay

        self.__api_key = api_key

        self.session = session_factory()

    async def __call__(
        self,
        method: ApiMethod[ApiType],
        retries: int | None = None,
        timeout: Number | None | EllipsisType = ...,
        sleep_threshold: Number | None = None,
        retry_delay: Number | None = None,
    ) -> ApiType:
        """Send `method` and return its result.

        Per-call `retries`, `timeout`, `sleep_threshold` and `retry_delay` override the
        client's own; `timeout=None` waits with no limit.

        Returns:
            The method's result, typed by its `__returning__` model.

        Raises:
            ApiError: The API returned an error; the subclass matches its error id.
            TooManyRequests: Still rate limited after `retries` attempts, or asked to wait
                longer than `sleep_threshold`.
            TimeoutError: The request timed out; it is not sent again.
            ConnectionFailedError: The connection could not be opened.
            ValueError: `retries` is less than 1.
            RuntimeError: The session was not started (use `async with Client(...)`).
        """
        return await self.session(
            method,
            self._build_request(method),
            retries=self.retries if retries is None else retries,
            # None means no limit, so `...` stands for "not given" here
            timeout=self.timeout if isinstance(timeout, EllipsisType) else timeout,
            sleep_threshold=self.sleep_threshold if sleep_threshold is None else sleep_threshold,
            retry_delay=self.retry_delay if retry_delay is None else retry_delay,
        )

    async def __aenter__(self) -> Self:
        """Start the session and return the client."""
        await self.start()
        return self

    async def __aexit__(self, *exc_info: object) -> None:
        """Stop the session."""
        await self.stop()

    async def start(self) -> None:
        """Start the underlying session."""
        await self.session.start()

    async def stop(self) -> None:
        """Stop the underlying session."""
        await self.session.stop()

    @property
    def api_key(self) -> str:
        """The API key sent with every request."""
        return self.__api_key

    def _build_request(self, method: ApiMethod) -> RequestData:
        return RequestData(
            method=cast("Literal['GET', 'POST']", method.__request_method__),
            headers={API_KEY_HEADER: self.api_key},
            url=f"{self.base_url.rstrip('/')}/{method.__request_path__}",
            json_data=method.model_dump(),
        )


__all__ = ("Client",)
