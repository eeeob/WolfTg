"""AwaitableRunner: the private loop owner behind Client(use_awaitable_runner=True).

It replaces pytrove's SyncAwaitableRunner, removed in pytrove 2.0. These tests
lock the lifecycle guarantees the old class gave the sync Client.
"""

from __future__ import annotations as _annotations

import asyncio
import threading
import time
import warnings
from typing import TYPE_CHECKING, NoReturn

import pytest

from WolfTg import Client
from WolfTg.errors import BadRequest
from WolfTg.methods import GetBalance
from WolfTg.synchronous.runner import AwaitableRunner

from support import ERR_BODY

if TYPE_CHECKING:
    from collections.abc import Callable

    from WolfTg import AsyncClient
    from WolfTg.methods import ApiMethod

    from support import SyncFactory

# Upper bound for anything that must not hang; a failure here means a deadlock.
GUARD = 5


def _in_thread(
    target: Callable[..., object], *args: object
) -> tuple[threading.Thread, dict[str, object]]:
    box: dict[str, object] = {}

    def body() -> None:
        try:
            box["result"] = target(*args)
        except BaseException as exc:
            box["error"] = exc

    thread = threading.Thread(target=body, daemon=True)
    thread.start()
    return thread, box


# --- lazy start / basic run -------------------------------------------------


def test_no_loop_thread_until_the_first_run() -> None:
    runner = AwaitableRunner()
    assert not runner.running

    assert runner.run(asyncio.sleep(0, result=7)) == 7
    assert runner.running

    runner.close()
    assert not runner.running
    assert runner.closed


def test_exceptions_from_the_awaitable_reach_the_caller() -> None:
    async def boom() -> NoReturn:
        msg = "x"
        raise ValueError(msg)

    runner = AwaitableRunner()
    with pytest.raises(ValueError, match="x"):
        runner.run(boom())

    # the loop survives an ordinary exception
    assert runner.run(asyncio.sleep(0, result=1)) == 1
    runner.close()


def test_runs_while_a_loop_is_running_in_the_calling_thread() -> None:
    runner = AwaitableRunner()

    async def main() -> str:
        return runner.run(asyncio.sleep(0, result="ok"))

    assert asyncio.run(main()) == "ok"
    runner.close()


# --- close() ----------------------------------------------------------------


def test_close_lets_background_tasks_finish() -> None:
    """Regression: the plain pytrove 2.0 recipe drops tasks a handler spawned."""

    done = []

    async def background() -> None:
        await asyncio.sleep(0.05)
        done.append("bg")

    async def handler() -> None:
        asyncio.get_running_loop().create_task(background())

    runner = AwaitableRunner()
    runner.run(handler())
    runner.close()

    assert done == ["bg"]


def test_close_waits_for_a_caller_blocked_on_a_running_handler() -> None:
    """Regression: stopping mid-handler must not leave the caller blocked forever."""

    started = threading.Event()

    async def slow() -> str:
        started.set()
        await asyncio.sleep(0.1)
        return "finished"

    runner = AwaitableRunner()
    thread, box = _in_thread(runner.run, slow())
    assert started.wait(GUARD)

    runner.close()
    thread.join(GUARD)

    assert not thread.is_alive()
    assert box == {"result": "finished"}


def test_close_is_idempotent_across_threads() -> None:
    runner = AwaitableRunner()
    runner.run(asyncio.sleep(0))

    threads = [_in_thread(runner.close)[0] for _ in range(4)]
    for thread in threads:
        thread.join(GUARD)

    assert not any(t.is_alive() for t in threads)
    runner.close()
    assert runner.closed


def test_close_without_any_run_is_a_noop() -> None:
    runner = AwaitableRunner()
    runner.close()
    assert runner.closed and not runner.running


def test_run_after_close_raises_and_closes_the_coroutine() -> None:
    runner = AwaitableRunner()
    runner.close()

    coro = asyncio.sleep(0)
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        with pytest.raises(RuntimeError, match="closed"):
            runner.run(coro)

    assert coro.cr_frame is None  # closed, so no "never awaited" warning later


def test_close_from_inside_a_handler_does_not_deadlock() -> None:
    runner = AwaitableRunner()

    async def handler() -> str:
        runner.close()
        await asyncio.sleep(0)
        return "after-close"

    thread, box = _in_thread(runner.run, handler())
    thread.join(GUARD)

    assert not thread.is_alive()
    assert box == {"result": "after-close"}
    assert runner.closed


# --- hostile handlers -------------------------------------------------------


def test_system_exit_reaches_the_caller_and_keeps_the_loop_alive() -> None:
    """Regression: SystemExit used to kill the loop thread and hang the caller."""

    async def exits() -> NoReturn:
        raise SystemExit(3)

    runner = AwaitableRunner()
    thread, box = _in_thread(runner.run, exits())
    thread.join(GUARD)

    assert not thread.is_alive()
    assert isinstance(box.get("error"), SystemExit)
    assert runner.run(asyncio.sleep(0, result=1)) == 1
    runner.close()


def test_reentrant_run_from_the_loop_thread_is_refused_not_deadlocked() -> None:
    runner = AwaitableRunner()

    async def reenter() -> bool:
        inner = asyncio.sleep(0)
        with pytest.raises(RuntimeError):
            runner.run(inner)
        return inner.cr_frame is None

    thread, box = _in_thread(runner.run, reenter())
    thread.join(GUARD)

    assert not thread.is_alive()
    assert box == {"result": True}
    runner.close()


def test_timeout_bounds_the_wait() -> None:
    runner = AwaitableRunner(timeout=0.05)

    start = time.monotonic()
    with pytest.raises(Exception) as info:
        runner.run(asyncio.sleep(10))

    assert time.monotonic() - start < GUARD
    assert "Timeout" in type(info.value).__name__
    runner.close()


# --- through the sync Client ------------------------------------------------


def test_client_async_handler_spawned_task_finishes_on_stop(sync_factory: SyncFactory) -> None:
    done = []

    async def background() -> None:
        await asyncio.sleep(0.05)
        done.append("bg")

    async def handler(error: Exception, client: Client | AsyncClient, method: ApiMethod) -> None:
        asyncio.get_running_loop().create_task(background())

    client = Client(
        api_key="K",
        session_factory=sync_factory([(400, ERR_BODY)]),
        error_handlers={BadRequest: handler},
        use_awaitable_runner=True,
    )

    with client:
        with pytest.raises(BadRequest):
            client(GetBalance())

    assert done == ["bg"]


# --- the runner's lifecycle on the sync Client --------------------------------


def test_runner_is_created_on_start_and_closed_on_stop(sync_factory: SyncFactory) -> None:
    client = Client(
        api_key="K", session_factory=sync_factory([(400, ERR_BODY)]), use_awaitable_runner=True
    )
    assert client._awaitable_runner is None

    client.start()
    runner = client._awaitable_runner
    assert runner is not None

    client.stop()
    assert client._awaitable_runner is None
    assert not runner.running


def test_restart_creates_a_fresh_runner(sync_factory: SyncFactory) -> None:
    client = Client(
        api_key="K", session_factory=sync_factory([(400, ERR_BODY)]), use_awaitable_runner=True
    )

    client.start()
    first = client._awaitable_runner
    client.stop()

    client.start()
    second = client._awaitable_runner
    client.stop()

    assert second is not first


def test_runner_is_not_created_without_the_flag(sync_factory: SyncFactory) -> None:
    client = Client(api_key="K", session_factory=sync_factory([(400, ERR_BODY)]))
    client.start()

    assert client._awaitable_runner is None

    client.stop()
