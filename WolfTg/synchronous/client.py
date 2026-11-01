"""Synchronous `Client`."""

from __future__ import annotations as _annotations

from typing import Any, TYPE_CHECKING

from pytrove import iscoroutinefunction_wrapped, safe_call, run_awaitable_sync
from ..models import ApiConfig, api_config
from ..base_client import BaseClient, ErrorHandler, ErrorHandlersArg

from .session import Session, RequestsSession
from .runner import AwaitableRunner

import sys

if TYPE_CHECKING:
    from pytrove.typings import Number
    from collections.abc import Callable
    from ..types import ApiType
    from ..methods import ApiMethod

if sys.version_info >= (3, 11):
    from typing import Self
else:
    from typing_extensions import Self


class Client(BaseClient[Session]):
    """Synchronous WolfTg API client; call it with an `ApiMethod` to send a request."""

    def __init__(
        self,
        api_key: str,
        config: ApiConfig = api_config,
        session_factory: Callable[..., Session] = RequestsSession,
        session_args: tuple[Any, ...] | None = None,
        session_kwargs: dict[str, Any] | None = None,
        context: dict[str, Any] | None = None,
        error_handlers: dict[type[Exception], ErrorHandler] | None = None,
        use_awaitable_runner: bool = False,
    ) -> None:
        """Create the client and its session.

        Args:
            api_key: WolfTg API key sent with every request.
            config: Base URL and API key header.
            session_factory: Builds the session; called with the client, then
                `session_args` and `session_kwargs`.
            session_args: Extra positional arguments for `session_factory`.
            session_kwargs: Extra keyword arguments for `session_factory`.
            context: Context merged into every method this client sends.
            error_handlers: Handlers called by exception type before an error is re-raised.
            use_awaitable_runner: Run async error handlers on one background event loop
                started by `start()`.
        """
        super().__init__(
            api_key,
            session=session_factory(self, *(session_args or ()), **(session_kwargs or {})),
            config=config,
            context=context,
            error_handlers=error_handlers,
        )

        self._use_awaitable_runner = use_awaitable_runner
        self._awaitable_runner: AwaitableRunner | None = None

    def __call__(
        self,
        method: ApiMethod[ApiType],
        retries: int | None = None,
        timeout: Number | None = None,
        sleep_threshold: Number | None = None,
        error_handlers: ErrorHandlersArg | None = None,
    ) -> ApiType:
        """Send `method` and return its result.

        Arguments left as None use the session defaults. On an exception, the matching
        error handler (if any) is called, then the exception is re-raised.
        """
        self._apply_context(method)

        try:
            return self.session(
                method, retries=retries, timeout=timeout, sleep_threshold=sleep_threshold
            )
        except Exception as e:
            handler = self.get_error_handler(
                e, method, extra=self._normalize_error_handlers(error_handlers)
            )

            if handler is not None:
                if iscoroutinefunction_wrapped(handler):
                    coro = handler(e, self, method)

                    if self._awaitable_runner is not None:
                        safe_call(
                            self._awaitable_runner.run, coro, include_exc=Exception, log_exc=True
                        )
                    else:
                        safe_call(run_awaitable_sync, coro, include_exc=Exception, log_exc=True)
                else:
                    safe_call(handler, e, self, method, include_exc=Exception, log_exc=True)

            raise

    def __enter__(self) -> Self:
        """Start the client."""
        self.start()
        return self

    def __exit__(self, *exc_info: object) -> None:
        """Stop the client."""
        self.stop()

    def start(self) -> None:
        """Start the session and, if enabled, the awaitable runner."""
        self.session.start()

        if self._use_awaitable_runner and self._awaitable_runner is None:
            self._awaitable_runner = AwaitableRunner()

    def stop(self) -> None:
        """Stop the session and close the awaitable runner."""
        self.session.stop()

        if self._awaitable_runner is not None:
            self._awaitable_runner.close()
            self._awaitable_runner = None
