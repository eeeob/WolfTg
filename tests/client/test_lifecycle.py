"""Client/session lifecycle: start, stop, reuse, and misuse."""

from __future__ import annotations as _annotations

from functools import partial
from typing import TYPE_CHECKING

import pytest

from WolfTg import Client
from WolfTg.methods import UserGetBalance
from WolfTg.session import AiohttpSession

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
        assert (await client(UserGetBalance())).total == 1.0
    finally:
        await client.stop()


async def test_context_manager_starts_and_stops(session_factory: SessionFactory) -> None:
    async with Client(api_key="K", session_factory=session_factory()) as client:
        result = await client(UserGetBalance())

    assert result.total == 1.0


# --- constructor plumbing ------------------------------------------------


def test_session_class_is_built_with_no_arguments() -> None:
    assert isinstance(Client(api_key="K").session, AiohttpSession)


def test_partial_sets_the_options_of_the_session() -> None:
    client = Client(api_key="K", session_factory=partial(AiohttpSession, limit=4))

    assert isinstance(client.session, AiohttpSession)
    assert client.session._connector_init["limit"] == 4


def test_api_key_is_read_only(session_factory: SessionFactory) -> None:
    client = Client(api_key="SECRET", session_factory=session_factory())

    assert client.api_key == "SECRET"

    with pytest.raises(AttributeError):
        client.api_key = "other"  # ty: ignore[invalid-assignment]  # the test asserts this fails


@pytest.mark.parametrize("base_url", ["https://example.test/api", "https://example.test/api/"])
async def test_request_carries_the_url_verb_key_and_body(
    session_factory: SessionFactory, base_url: str
) -> None:
    client = Client(api_key="SECRET", session_factory=session_factory(), base_url=base_url)
    await client(UserGetBalance())

    assert isinstance(client.session, FakeSession)
    request = client.session.last_request
    assert request.url == "https://example.test/api/User/GetBalance"
    assert request.method == "GET"
    assert request.headers == {"X-API-Key": "SECRET"}
    assert request.json_data == {}
