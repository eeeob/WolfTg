"""API connection settings and the request data built from an `ApiMethod`."""

from __future__ import annotations as _annotations

from typing import Literal, Any, TYPE_CHECKING, cast
from dataclasses import dataclass, field

if TYPE_CHECKING:
    from .methods import ApiMethod


@dataclass(frozen=True, slots=True)
class RequestData:
    """HTTP request ready to be sent by a session."""

    method: Literal["GET", "POST"]
    # خارج repr: الـ headers تحمل الـ API key والـ body قد يحمل password أو code
    headers: dict[str, str] = field(repr=False)
    url: str
    json_data: dict[str, Any] | None = field(default=None, repr=False)


@dataclass(frozen=True, slots=True)
class ApiConfig:
    """Base URL and API key header used to build requests."""

    base_url: str = "https://wolf-tg.com/api/{api_method}"
    api_key_header: str = "X-API-Key"

    def build_request(self, api_key: str, api_method: ApiMethod) -> RequestData:
        """Build the request that calls `api_method` with `api_key`."""
        return RequestData(
            method=cast("Literal['GET', 'POST']", api_method.__request_method__.upper()),
            headers={self.api_key_header: api_key},
            url=self.base_url.format_map({"api_method": type(api_method).__name__}),
            json_data=api_method.model_dump(),
        )


api_config = ApiConfig()


__all__ = (
    "RequestData",
    "ApiConfig",
    "api_config",
)
