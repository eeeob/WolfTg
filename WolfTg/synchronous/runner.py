"""Background event loop that runs async error handlers for the synchronous client."""

from __future__ import annotations as _annotations

from typing import TypeVar, TYPE_CHECKING, cast

from pytrove import run_awaitable_sync

import asyncio
import threading

if TYPE_CHECKING:
    from collections.abc import Awaitable


T = TypeVar("T")


class AwaitableRunner:
    """Run awaitables from synchronous code on one event loop owned by a daemon thread.

    Replaces pytrove's `SyncAwaitableRunner` (removed in pytrove 2.0), keeping only
    what `Client` relies on: a lazy start, a `running` flag, and an idempotent,
    thread-safe `close()` that lets pending work finish first.
    """

    def __init__(self, timeout: float | None = None) -> None:
        """Create a runner whose `run()` waits at most `timeout` seconds (None: no limit)."""
        self.timeout = timeout
        self._cond = threading.Condition()
        self._loop: asyncio.AbstractEventLoop | None = None
        self._thread: threading.Thread | None = None
        self._in_flight = 0
        self._closed = False

    @property
    def running(self) -> bool:
        """Whether the event loop is running."""
        loop = self._loop
        return loop is not None and loop.is_running()

    @property
    def closed(self) -> bool:
        """Whether `close()` was called."""
        return self._closed

    def run(self, awaitable: Awaitable[T]) -> T:
        """Run `awaitable` on the runner's event loop and return its result.

        Raises:
            RuntimeError: The runner is closed, or it is called from the loop's own thread.
        """
        with self._cond:
            if self._closed:
                _close(awaitable)
                msg = "AwaitableRunner is closed"
                raise RuntimeError(msg)

            loop = self._loop or self._start()
            self._in_flight += 1

        try:
            # run_awaitable_sync يرفض الاستدعاء من thread الـ loop نفسه بدل أن يعلق فيه
            result, exc = run_awaitable_sync(_shielded(awaitable), loop, timeout=self.timeout)
        except RuntimeError:
            # رُفض قبل التشغيل أو فشل الـ handler نفسه؛ إغلاق coroutine منتهٍ لا أثر له
            _close(awaitable)
            raise
        finally:
            with self._cond:
                self._in_flight -= 1
                self._cond.notify_all()

        if exc is not None:
            raise exc

        return cast("T", result)

    def close(self) -> None:
        """Stop the event loop after pending runs finish; later calls do nothing."""
        with self._cond:
            if self._closed:
                return

            self._closed = True
            loop, thread = self._loop, self._thread

            if loop is None or thread is None:
                return

            on_loop_thread = threading.current_thread() is thread

            # الإغلاق من داخل handler لا ينتظر نفسه؛ وإلا ننتظر من ينتظر نتيجة على هذا الـ loop
            if not on_loop_thread:
                self._cond.wait_for(lambda: self._in_flight == 0)

        loop.call_soon_threadsafe(loop.stop)

        if not on_loop_thread:
            thread.join()

    def _start(self) -> asyncio.AbstractEventLoop:
        loop = asyncio.new_event_loop()
        ready = threading.Event()

        # run_awaitable_sync يرفض loop لم يبدأ بعد، فننتظر أول دورة له
        loop.call_soon(ready.set)

        thread = threading.Thread(
            target=_serve, args=(loop,), name="WolfTg-AwaitableRunner", daemon=True
        )
        thread.start()
        ready.wait()

        self._loop, self._thread = loop, thread
        return loop


def _serve(loop: asyncio.AbstractEventLoop) -> None:
    asyncio.set_event_loop(loop)

    try:
        loop.run_forever()
        # بعد الإيقاف: إكمال ما بقي (مثل مهام أطلقها handler دون انتظارها) قبل الإغلاق
        loop.run_until_complete(_drain())
        loop.run_until_complete(loop.shutdown_asyncgens())
    finally:
        loop.close()


async def _drain() -> None:
    while True:
        # دورة فارغة تسمح لطلبات أُرسلت قبيل الإيقاف بإنشاء مهامها أولاً
        await asyncio.sleep(0)
        pending = asyncio.all_tasks() - {asyncio.current_task()}

        if not pending:
            return

        await asyncio.gather(*pending, return_exceptions=True)


async def _shielded(awaitable: Awaitable[T]) -> tuple[T | None, BaseException | None]:
    try:
        return await awaitable, None
    except (SystemExit, KeyboardInterrupt) as exc:
        # تُعاد للمستدعي بدل أن تُسقط thread الـ loop فيبقى المستدعي ينتظر نتيجة لن تأتي
        return None, exc


def _close(awaitable: Awaitable[object]) -> None:
    if asyncio.iscoroutine(awaitable):
        awaitable.close()


__all__ = ("AwaitableRunner",)
