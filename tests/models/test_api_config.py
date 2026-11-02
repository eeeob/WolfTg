from __future__ import annotations as _annotations
from WolfTg.methods import GetBalance
from WolfTg.models import ApiConfig


def test_build_request_formats_url_and_auth_header() -> None:
    config = ApiConfig()
    method = GetBalance()

    req = config.build_request("SECRET_KEY", method)

    assert req.url == "https://wolf-tg.com/api/GetBalance"
    assert req.method == "GET"
    assert req.headers == {"X-API-Key": "SECRET_KEY"}
    assert req.json_data == {}
