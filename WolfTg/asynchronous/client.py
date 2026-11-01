"""`AsyncClient`: the asyncio entry point to the WolfTg API."""

from __future__ import annotations as _annotations

from typing import TYPE_CHECKING, Any

from pytrove import maybe_awaitable
from ..models import ApiConfig, api_config
from ..base_client import BaseClient, ErrorHandler, ErrorHandlersArg

from .session import AsyncIoSession, AiohttpSession

import sys

if TYPE_CHECKING:
    from collections.abc import Callable

    from pytrove.typings import Number
    from ..methods import ApiMethod
    from ..types import ApiType

if sys.version_info >= (3, 11):
    from typing import Self
else:
    from typing_extensions import Self


class AsyncClient(BaseClient[AsyncIoSession]):
    """Async WolfTg API client; call it with an `ApiMethod` to send a request."""

    def __init__(
        self,
        api_key: str,
        config: ApiConfig = api_config,
        session_factory: Callable[..., AsyncIoSession] = AiohttpSession,
        session_args: tuple[Any, ...] | None = None,
        session_kwargs: dict[str, Any] | None = None,
        context: dict[str, Any] | None = None,
        error_handlers: dict[type[Exception], ErrorHandler] | None = None,
    ) -> None:
        """Create the client and its session.

        Args:
            api_key: The WolfTg API key.
            config: API base URL and request settings.
            session_factory: Builds the session; called as
                `session_factory(client, *session_args, **session_kwargs)`.
            session_args: Extra positional arguments for `session_factory`.
            session_kwargs: Extra keyword arguments for `session_factory`.
            context: Default values merged into every method sent by this client.
            error_handlers: Handlers keyed by exception type (see `add_error_handler`).
        """
        super().__init__(
            api_key,
            session=session_factory(self, *(session_args or ()), **(session_kwargs or {})),
            config=config,
            context=context,
            error_handlers=error_handlers,
        )

    async def __call__(
        self,
        method: ApiMethod[ApiType],
        retries: int | None = None,
        timeout: Number | None = None,
        sleep_threshold: Number | None = None,
        error_handlers: ErrorHandlersArg | None = None,
    ) -> ApiType:
        """Send `method` and return its result.

        Per-call `retries`, `timeout` and `sleep_threshold` override the session
        defaults. On failure, the matching error handler (from `error_handlers`
        first, then the client's own) runs and the exception is re-raised.
        """
        self._apply_context(method)

        try:
            return await self.session(
                method, retries=retries, timeout=timeout, sleep_threshold=sleep_threshold
            )
        except Exception as e:
            handler = self.get_error_handler(
                e, method, extra=self._normalize_error_handlers(error_handlers)
            )
            if handler is not None:
                await maybe_awaitable(handler, e, self, method, return_exc=True)
            raise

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
