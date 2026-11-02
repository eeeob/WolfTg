"""`Client`: the asyncio entry point to the WolfTg API, plus error-handler types."""

from __future__ import annotations as _annotations

from weakref import WeakValueDictionary

from typing import TYPE_CHECKING, Any, TypeAlias

from pytrove import maybe_awaitable, validation
from pytrove.typings import MaybeCoroutineCallable

from .methods import ApiMethod
from .models import ApiConfig, api_config
from .session import AiohttpSession, Session

import sys

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable

    from pytrove.typings import Number
    from .types import ApiType

if sys.version_info >= (3, 11):
    from typing import Self
else:
    from typing_extensions import Self


ErrorHandler: TypeAlias = MaybeCoroutineCallable[[Exception, "Client", "ApiMethod"], Any]
NormalizedErrorHandlers: TypeAlias = dict[
    type[Exception], dict[type[ApiMethod] | None, ErrorHandler]
]
ErrorHandlersArg: TypeAlias = dict[type[Exception], ErrorHandler] | NormalizedErrorHandlers


class Client:
    """WolfTg API client; await it with an `ApiMethod` to send a request.

    Use it as `async with Client(api_key=...) as client:` so the session is started
    and closed; from synchronous code, wrap the calls in `asyncio.run(...)`.
    """

    def __init__(
        self,
        api_key: str,
        config: ApiConfig = api_config,
        session_factory: Callable[..., Session] = AiohttpSession,
        session_args: tuple[Any, ...] | None = None,
        session_kwargs: dict[str, Any] | None = None,
        context: dict[str, Any] | None = None,
        error_handlers: ErrorHandlersArg | None = None,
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
        self.config = config

        # exception type -> method type -> handler. `None` as the method type
        # means "any method" -- how a plain handler value is stored, and the
        # same key `add_error_handler` falls back to when no `methods` is
        # given. The constructor also accepts an already-nested dict directly.
        self.error_handlers: NormalizedErrorHandlers = self._normalize_error_handlers(
            error_handlers
        )

        self.__api_key = api_key
        self.__context: dict[str, Any] = dict(context or {})

        # Which ApiMethod instances THIS client has already injected its own
        # context into -- scoped per client, so a different client reusing the
        # same instance still gets its one shot. ApiMethod isn't hashable
        # (plain pydantic models aren't), so it can't be a WeakSet element or
        # a WeakKeyDictionary key -- both need to hash the referent. Keying by
        # id() sidesteps that (an int is always hashable), and a
        # WeakValueDictionary only requires the *value* to support weak refs,
        # which ApiMethod does -- entries are evicted automatically once the
        # instance is garbage-collected, with no manual finalizer needed, and
        # a later object reusing the same id() can't be mistaken for the
        # original since the old entry is already gone by then.
        self.__ctx_applied_ids: WeakValueDictionary[int, ApiMethod] = WeakValueDictionary()

        # آخر خطوة: الـ session_factory يستلم عميلًا مكتمل الإعداد
        self.session = session_factory(self, *(session_args or ()), **(session_kwargs or {}))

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

    @property
    def api_key(self) -> str:
        """The API key sent with every request."""
        return self.__api_key

    @property
    def context(self) -> dict[str, Any]:
        """Default values merged into every method sent by this client."""
        return self.__context

    @staticmethod
    def _normalize_error_handlers(
        error_handlers: ErrorHandlersArg | None,
    ) -> NormalizedErrorHandlers:
        """Normalize either accepted shape into method-type -> handler buckets.

        Accepts a plain `{exc_type: handler}` mapping (applies to every
        method) or an already-nested `{exc_type: {method_type: handler}}`
        mapping, and normalizes both into the latter shape.
        """
        return {
            exc_type: (
                dict(value)
                if isinstance(value, dict)
                else {None: value}
                if callable(value)
                else validation(
                    False,
                    TypeError(
                        "error_handlers values must be callables or dictionaries of method types to callables"
                    ),
                )
            )
            for exc_type, value in (error_handlers or {}).items()
        }

    def add_error_handler(
        self,
        exc_type: type[Exception],
        handler: ErrorHandler,
        methods: Iterable[type[ApiMethod]] | None = None,
    ) -> None:
        """Register a handler for `exc_type`.

        With `methods` omitted, the handler applies to every `ApiMethod`.
        With `methods` given, it only applies when the failing call used one
        of those method types -- a call with a different method type falls
        through to a method-less handler registered for the same (or a
        parent) exception type, if any.
        """
        bucket = self.error_handlers.setdefault(exc_type, {})

        if methods is None:
            bucket[None] = handler
            return

        for method_type in methods:
            bucket[method_type] = handler

    def get_error_handler(
        self,
        error: Exception,
        method: ApiMethod | type[ApiMethod] | None = None,
        extra: NormalizedErrorHandlers | None = None,
    ) -> ErrorHandler | None:
        """Resolve the handler for `error` (optionally scoped to `method`).

        `extra` is consulted before `self.error_handlers` at each exception
        class in the MRO -- it's how a single call's one-off handlers take
        priority over the client's own, without replacing them outright.
        """
        if not self.error_handlers and not extra:
            return None

        method_type = (
            method if isinstance(method, type) else type(method) if method is not None else None
        )

        for cls in type(error).__mro__:
            for handlers in (extra, self.error_handlers):
                if not handlers:
                    continue

                bucket = handlers.get(cls)
                if bucket is None:
                    continue

                if method_type is not None and (handler := bucket.get(method_type)) is not None:
                    return handler

                if (handler := bucket.get(None)) is not None:
                    return handler

        return None

    def _apply_context(self, method: ApiMethod) -> ApiMethod:
        if not self.context:
            return method

        if (key := id(method)) not in self.__ctx_applied_ids:
            self.__ctx_applied_ids[key] = method
            method._merge_client_ctx(self.context)

        return method


__all__ = (
    "Client",
    "ErrorHandler",
    "ErrorHandlersArg",
    "NormalizedErrorHandlers",
)
