"""Stand-in `RequestsSession` when the `sync` extra (`requests`) is not installed."""

from __future__ import annotations as _annotations

from typing import Any

MISSING_EXTRA = 'The sync client needs the `sync` extra. Run: pip install "WolfTg[sync]"'


def is_missing_requests(exc: ImportError) -> bool:
    """Return whether `exc` comes from `requests` itself not being installed."""
    return (exc.name or "").partition(".")[0] == "requests"


def unavailable(name: str) -> type:
    """Build a class named `name` that raises `ImportError` with the install command."""

    def __init__(self: object, *args: Any, **kwargs: Any) -> None:
        raise ImportError(MISSING_EXTRA)

    return type(name, (), {"__init__": __init__, "__doc__": f"Unavailable: {MISSING_EXTRA}"})


# Client يستخدمه افتراضيًا، فإنشاء Client بلا session_factory يعطي رسالة التثبيت
RequestsSession = unavailable("RequestsSession")
