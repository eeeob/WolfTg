"""The base install is async-only; `requests` arrives with the `sync` extra."""

from __future__ import annotations as _annotations

import subprocess
import sys

# يحجب requests في عملية مستقلة كأن الـ extra غير مثبّت
WITHOUT_REQUESTS = """
import sys
sys.modules["requests"] = None
import WolfTg
from WolfTg import AsyncClient, Client
AsyncClient(api_key="K")
try:
    Client(api_key="K")
except ImportError as exc:
    print(exc)
"""


def test_without_requests_only_the_default_sync_transport_is_unavailable() -> None:
    result = subprocess.run(  # noqa: S603 -- runs this interpreter on a fixed script
        [sys.executable, "-c", WITHOUT_REQUESTS],
        capture_output=True,
        text=True,
        check=True,
    )

    assert 'pip install "WolfTg[sync]"' in result.stdout
