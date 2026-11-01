"""Session transport built on `requests`."""

from __future__ import annotations as _annotations

from typing import Any, TYPE_CHECKING

from requests.adapters import HTTPAdapter
from requests import Session as ReqSession
from requests.exceptions import Timeout as ReqTimeout

from .session import Session

if TYPE_CHECKING:
    from pytrove.typings import Number
    from ...models import RequestData


class RequestsSession(Session):
    """Session that sends requests with a pooled `requests.Session`."""

    def __init__(
        self,
        *args: Any,
        pool_connections: int = 10,
        pool_maxsize: int = 30,
        **kw: Any,
    ) -> None:
        """Create the session; `args` and `kw` go to `Session`, the pool sizes to `HTTPAdapter`."""
        super().__init__(*args, **kw)

        self._session: ReqSession | None = None
        self._adapter_init = {
            "pool_connections": pool_connections,
            "pool_maxsize": pool_maxsize,
        }

    def make_request(
        self, request_data: RequestData, *, timeout: Number | None = None
    ) -> tuple[int, str]:
        """Send `request_data` and return the status code and response text.

        Raises:
            RuntimeError: The session is not started.
            TimeoutError: The request timed out.
        """
        if self._session is None:
            msg = "Session is not started. Call start() first."
            raise RuntimeError(msg)

        if timeout is None:
            timeout = self.timeout

        # requests raises its own Timeout (an OSError), which is NOT a builtin
        # TimeoutError -- translate it so the base session's retry loop sees it.
        try:
            resp = self._session.request(
                request_data.method,
                request_data.url,
                headers=request_data.headers,
                json=request_data.json_data,
                timeout=timeout,
            )
        except ReqTimeout as e:
            raise TimeoutError(str(e)) from e

        return resp.status_code, resp.text

    def start(self) -> None:
        """Open the HTTP session; does nothing if it is already open."""
        if self._session is None:
            self._session = ReqSession()
            adapter = HTTPAdapter(
                pool_connections=self._adapter_init["pool_connections"],
                pool_maxsize=self._adapter_init["pool_maxsize"],
            )
            self._session.mount("https://", adapter)
            self._session.mount("http://", adapter)

    def stop(self) -> None:
        """Close the HTTP session; does nothing if it is not open."""
        if self._session is not None:
            self._session.close()
            self._session = None
