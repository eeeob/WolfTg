"""Context propagation, and the reuse rules around it.

A method carries per-call state: the client merges its own context into the
instance before sending. Three different actors can touch that state, with
three different outcomes on reuse:

- The USER calling `with_ctx()` a second time on the same instance gets a
  UserWarning (they are explicitly overwriting their own earlier call), but
  the update still goes through. This tracks the user's own repeated calls
  specifically -- a client's context merge does not count towards it, so the
  user's very first `with_ctx()` call is always silent even if a client
  already merged its context into the instance beforehand.
- The SAME CLIENT injecting its own context into an instance it has
  *already* injected into before (tracked per client instance) is silently
  refused -- no warning, the existing value is just left alone.
- A DIFFERENT CLIENT injecting its own context into an instance some other
  client already merged context into gets a UserWarning (their two contexts
  are about to be mixed on the same instance), but the merge still happens.
"""

from __future__ import annotations as _annotations

import gc
import warnings
from typing import TYPE_CHECKING

from WolfTg import Client
from WolfTg.methods import GetBalance
from WolfTg.models import ApiConfig

from support import OK_BODY, FakeSession, rate_limited_body

if TYPE_CHECKING:
    from support import SessionFactory


# --- context merging -----------------------------------------------------


async def test_client_context_is_applied_to_method(session_factory: SessionFactory) -> None:
    client = Client(api_key="K", session_factory=session_factory(), context={"request_id": "abc"})
    method = GetBalance()

    await client(method)

    assert method.context == {"request_id": "abc"}


async def test_caller_context_wins_over_client_context(session_factory: SessionFactory) -> None:
    client = Client(
        api_key="K",
        session_factory=session_factory(),
        context={"request_id": "client-default", "extra": "keep"},
    )
    method = GetBalance().with_ctx(request_id="caller-set")

    await client(method)

    assert method.context == {"request_id": "caller-set", "extra": "keep"}


async def test_client_without_context_leaves_caller_context_alone(
    session_factory: SessionFactory,
) -> None:
    client = Client(api_key="K", session_factory=session_factory())
    method = GetBalance().with_ctx(mine="kept")

    await client(method)

    assert method.context == {"mine": "kept"}


async def test_method_without_any_context_stays_empty(session_factory: SessionFactory) -> None:
    client = Client(api_key="K", session_factory=session_factory())
    method = GetBalance()

    await client(method)

    assert method.context is None


def test_context_is_never_sent_over_the_wire() -> None:
    """Context is local metadata for handlers -- it must not reach the API."""

    method = GetBalance().with_ctx(internal_secret="do-not-send")
    request = ApiConfig().build_request("KEY", method)

    assert "internal_secret" not in str(request.json_data)
    assert request.json_data == {}


# --- user-facing with_ctx() warning ---------------------------------------


def test_first_with_ctx_call_never_warns() -> None:
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        GetBalance().with_ctx(a=1)

    assert caught == []


def test_second_with_ctx_call_warns_and_still_merges() -> None:
    method = GetBalance().with_ctx(a=1)

    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        method.with_ctx(b=2)

    assert len(caught) == 1
    assert issubclass(caught[0].category, UserWarning)
    assert "GetBalance" in str(caught[0].message)
    assert method.context == {"a": 1, "b": 2}


async def test_first_with_ctx_call_never_warns_even_after_a_client_already_merged(
    session_factory: SessionFactory,
) -> None:
    """The warning tracks the USER's own repeated with_ctx calls specifically
    -- a client merging its context in first does not count as a "first use",
    so the user's very first with_ctx call still stays silent."""

    client = Client(api_key="K", session_factory=session_factory(), context={"tenant": "alpha"})
    method = GetBalance()
    await client(method)

    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        method.with_ctx(user_key="mine")

    assert caught == []
    assert method.context == {"tenant": "alpha", "user_key": "mine"}


async def test_second_with_ctx_call_warns_even_with_a_client_merge_in_between(
    session_factory: SessionFactory,
) -> None:
    client = Client(api_key="K", session_factory=session_factory(), context={"tenant": "alpha"})
    method = GetBalance().with_ctx(first="call")
    await client(method)

    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        method.with_ctx(second="call")

    assert len(caught) == 1


# --- client-side silent refusal (per-client) ------------------------------


async def test_client_reinjecting_into_the_same_method_is_silently_refused(
    session_factory: SessionFactory,
) -> None:
    """No warning here -- reusing a shared "template" method on one client is
    a normal pattern, unlike the user explicitly calling with_ctx again."""

    client = Client(api_key="K", session_factory=session_factory(), context={"tenant": "alpha"})
    method = GetBalance()
    await client(method)

    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        await client(method)

    assert caught == []
    assert method.context == {"tenant": "alpha"}


async def test_refusal_is_scoped_per_client_not_global(session_factory: SessionFactory) -> None:
    """A different client reusing the same instance still gets its own first
    injection (its own bookkeeping is untouched) -- but that injection now
    carries a cross-client warning."""

    alpha = Client(api_key="A", session_factory=session_factory(), context={"tenant": "alpha"})
    beta = Client(api_key="B", session_factory=session_factory(), context={"tenant": "beta"})
    method = GetBalance()

    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        await alpha(method)
        assert caught == []  # first client ever -- no warning

        await beta(method)
        assert len(caught) == 1
        assert issubclass(caught[0].category, UserWarning)
        assert "GetBalance" in str(caught[0].message)

    # beta's own per-client bookkeeping did not refuse the call -- the merge
    # went through; the existing value already on the instance simply wins
    # on the conflicting key, same as the normal "caller context wins" rule.
    assert method.context == {"tenant": "alpha"}


async def test_reuse_on_a_client_with_no_context_is_a_pure_noop(
    session_factory: SessionFactory,
) -> None:
    client = Client(api_key="K", session_factory=session_factory())
    method = GetBalance()

    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        await client(method)
        await client(method)
        await client(method)

    assert caught == []
    assert method.context is None


async def test_internal_retries_do_not_trigger_client_refusal(
    session_factory: SessionFactory,
) -> None:
    """The refusal check is per client-level call, not per HTTP attempt --
    the retry loop reusing the instance internally must merge exactly once
    and keep retrying normally."""

    client = Client(
        api_key="K",
        session_factory=session_factory(
            responses=[(420, rate_limited_body(0)), (200, OK_BODY)],
            retries=3,
            sleep_threshold=60,
        ),
        context={"x": 1},
    )

    result = await client(GetBalance())

    assert result.total == 1.0
    assert isinstance(client.session, FakeSession)
    assert client.session.calls == 2


# --- cross-client warning (a *different* client merging into the same
# instance) ------------------------------------------------------------


async def test_third_distinct_client_warns_again(session_factory: SessionFactory) -> None:
    one = Client(api_key="1", session_factory=session_factory(), context={"x": 1})
    two = Client(api_key="2", session_factory=session_factory(), context={"x": 2})
    three = Client(api_key="3", session_factory=session_factory(), context={"x": 3})
    method = GetBalance()

    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        await one(method)
        await two(method)
        await three(method)

    assert len(caught) == 2


async def test_same_client_reused_after_a_second_client_does_not_rewarn(
    session_factory: SessionFactory,
) -> None:
    """The cross-client flag only cares about *some other* client having
    already merged -- the originating client's own repeats stay silent."""

    alpha = Client(api_key="A", session_factory=session_factory(), context={"tenant": "alpha"})
    beta = Client(api_key="B", session_factory=session_factory(), context={"tenant": "beta"})
    method = GetBalance()

    await alpha(method)
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        await beta(method)
        assert len(caught) == 1

        await alpha(method)  # alpha's own bookkeeping already refuses this silently
        assert len(caught) == 1


async def test_no_cross_client_warning_when_second_client_has_no_context(
    session_factory: SessionFactory,
) -> None:
    """Nothing is merged if the client has no context configured, so there is
    nothing to warn about."""

    alpha = Client(api_key="A", session_factory=session_factory(), context={"tenant": "alpha"})
    no_ctx_client = Client(api_key="B", session_factory=session_factory())
    method = GetBalance()

    await alpha(method)
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        await no_ctx_client(method)

    assert caught == []


# --- per-client weakref bookkeeping ----------------------------------------


async def test_tracking_entry_is_garbage_collected_with_the_method(
    session_factory: SessionFactory,
) -> None:
    client = Client(api_key="K", session_factory=session_factory(), context={"x": 1})
    method = GetBalance()
    await client(method)

    tracked_ids = vars(client)["_Client__ctx_applied_ids"]
    method_id = id(method)
    assert method_id in tracked_ids

    del method
    gc.collect()

    assert method_id not in tracked_ids
