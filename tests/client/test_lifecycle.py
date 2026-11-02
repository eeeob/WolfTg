"""Client/session lifecycle: start, stop, reuse, and misuse."""

from __future__ import annotations as _annotations

from typing import TYPE_CHECKING, Any

import pytest

from WolfTg import Client
from WolfTg.methods import GetBalance

from support import FakeSession

if TYPE_CHECKING:
    from support import SessionFactory


async def test_stop_without_start_is_a_noop(session_factory: SessionFactory) -> None:
    await Client(api_key="K", session_factory=session_factory()).stop()


async def test_double_start_and_double_stop_are_idempotent(
    session_factory: SessionFactory,
) -> None:
    client = Client(api_key="K", session_factory=session_factory())

    await client.start()
    await client.start()
    await client.stop()
    await client.stop()


async def test_client_can_be_restarted_after_stop(session_factory: SessionFactory) -> None:
    client = Client(api_key="K", session_factory=session_factory())

    await client.start()
    await client.stop()
    await client.start()
    try:
        assert (await client(GetBalance())).total == 1.0
    finally:
        await client.stop()


async def test_context_manager_starts_and_stops(session_factory: SessionFactory) -> None:
    async with Client(api_key="K", session_factory=session_factory()) as client:
        result = await client(GetBalance())

    assert result.total == 1.0


# --- constructor plumbing ------------------------------------------------


def test_session_kwargs_reach_the_session(session_factory: SessionFactory) -> None:
    client = Client(
        api_key="K", session_factory=session_factory(), session_kwargs={"retries": 5, "timeout": 7}
    )

    assert client.session.retries == 5
    assert client.session.timeout == 7


def test_session_args_reach_the_session() -> None:
    seen: dict[str, tuple[Any, ...]] = {}

    class Recording(FakeSession):
        def __init__(self, client: Client, *args: Any, **kw: Any) -> None:
            seen["args"] = args
            super().__init__(client, **kw)

    Client(api_key="K", session_factory=Recording, session_args=("positional",))

    assert seen["args"] == ("positional",)


def test_api_key_is_read_only(session_factory: SessionFactory) -> None:
    client = Client(api_key="SECRET", session_factory=session_factory())

    assert client.api_key == "SECRET"

    with pytest.raises(AttributeError):
        client.api_key = "other"  # ty: ignore[invalid-assignment]  # the test asserts this fails


async def test_api_key_is_sent_as_auth_header(session_factory: SessionFactory) -> None:
    client = Client(api_key="SECRET", session_factory=session_factory())
    await client(GetBalance())

    assert isinstance(client.session, FakeSession)
    assert client.session.last_request.headers == {"X-API-Key": "SECRET"}
