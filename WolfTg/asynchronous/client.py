from typing import Any
from collections.abc import Callable

from pytrove.typings import Number
from pytrove import maybe_awaitable
from ..methods import ApiMethod
from ..types import ApiType
from ..models import ApiConfig, api_config
from ..base_client import BaseClient, ErrorHandler, ErrorHandlersArg

from .session import AsyncIoSession, AiohttpSession

import sys

if sys.version_info >= (3, 11):
    from typing import Self
else:
    from typing_extensions import Self




class AsyncClient(BaseClient[AsyncIoSession]):
    def __init__(
        self,
        api_key: str,
        config: ApiConfig = api_config,
        session_factory: Callable[..., AsyncIoSession] = AiohttpSession,
        session_args: tuple[Any, ...] | None = None,
        session_kwargs: dict[str, Any] | None = None,
        context: dict[str, Any] | None = None,
        error_handlers: dict[type[Exception], ErrorHandler] | None = None,
        ):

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

        self._apply_context(method)

        try:
            return await self.session(
                method,
                retries=retries,
                timeout=timeout,
                sleep_threshold=sleep_threshold
            )
        except Exception as e:
            handler = self.get_error_handler(
                e, method, extra=self._normalize_error_handlers(error_handlers)
            )
            if handler is not None:
                await maybe_awaitable(handler, e, self, method, return_exc=True)
            raise

    async def __aenter__(self) -> Self:
        await self.start()
        return self

    async def __aexit__(self, *exc_info) -> None:
        await self.stop()

    async def start(self):
        await self.session.start()

    async def stop(self):
        await self.session.stop()
