# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added

- `py.typed` marker, so type checkers use the package's inline annotations.
- Methods, their results and the exceptions are now generated from the API's OpenAPI schema by
  `compiler/compiler.py`.
- `Client(retries=..., timeout=..., sleep_threshold=..., retry_delay=...)`; each can also be set
  per call. `timeout=None` waits with no limit.
- `Client(base_url=...)`, the address of the API without the path of a method.
- With `retries` above 1, the API's `INTERNAL_SERVER_ERROR` and `API_UNAVAILABLE` errors and a
  connection that could not be opened are retried after `retry_delay` seconds (default 5).
- `ConnectionFailedError`, a builtin `ConnectionError`, for a connection that could not be opened.
- `ApiError.error_id`, `ApiError.message` and `ApiError.parameters`, the last one typed per error.

### Changed

- **Breaking:** works with the new WolfTg API only. The methods are named after its operations
  and live in one module each, together with their result (`UserGetBalance` and
  `UserGetBalanceResult`, from `WolfTg.methods`):

  | Before | Now |
  |---|---|
  | `GetBalance` | `UserGetBalance` |
  | `BuyAccount` | `TgAccountBuy` |
  | `GetCodeAccount` | `TgAccountGetLoginCode` |
  | `BuySessions` | `TgAccountBuySessions` |
  | `GetBuySessionsOrder` | `TgAccountGetBuySessionsOrder` |
  | `SellAccount` | `TgAccountSell` |
  | `SetCodeAccount` | `TgAccountSetLoginCode` |
  | `SetPasswordAccount` | `TgAccountSetPassword` |
  | `AvailableCountries`, `AvailableCountriesBySection` | `TgAccountGetBuyCountries`, `TgAccountGetSellCountries` |
  | `GetCountryInfo` | `TgAccountGetCountryInfo` |

  `TgAccountCancelSell` is new. The `country_code` field is now `region_code`.
- **Breaking:** the exceptions follow the error ids of the new API, and rate limits are HTTP 429.
  `ApiError.value` is replaced by `ApiError.parameters`
  (`e.parameters.retry_after` instead of `e.value`).
- **Breaking:** `Response` holds a failure in `error` (`id`, `message`, `parameters`) instead of
  `error_id`, `error_value` and `message`.
- **Breaking:** a custom `ApiMethod` must also define `__request_path__`.
- **Breaking:** `AiohttpSession` raises `ConnectionFailedError` instead of
  `aiohttp.ClientConnectorError`, which stays available as `__cause__`.
- **Breaking:** depends on `pytrove>=2.0` instead of `aldheeb-pytools`.
- **Breaking:** the library is async-only. `AsyncClient` is renamed `Client`, and the
  synchronous `Client` (built on `requests`) is removed. From synchronous code, wrap the
  calls in `asyncio.run`:

  ```python
  # before: with Client(api_key=...) as client: result = client(GetBalance())
  async def main():
      async with Client(api_key=...) as client:
          return await client(GetBalance())


  result = asyncio.run(main())
  ```

- **Breaking:** `WolfTg.synchronous`, `WolfTg.asynchronous`, `WolfTg.base_client` and
  `WolfTg.base_session` are replaced by `WolfTg.client` (`Client`) and `WolfTg.session`
  (`Session`, the base with the retry loop, and `AiohttpSession`).
- **Breaking:** `requests` is no longer a dependency.
- **Breaking:** `Session.check_response` is removed; responses are parsed directly in the
  event loop instead of a worker thread, since the bodies are small.
- **Breaking:** `Client` resolves the default `timeout`, so `None` in `Session.make_request`
  always means no limit.
- **Breaking:** the session no longer knows the client. `session_factory` is called with no
  arguments, and the client passes the session a ready `RequestData` (now in `WolfTg.session`)
  with the retry options, whose defaults live on `Client`.
- **Breaking:** a request that times out is no longer sent again, since the server may
  already have run it (a purchase, say).
  When the last attempt is still rate limited, `TooManyRequests` is raised instead of
  `TimeoutError`.
- **Breaking:** WolfTg no longer re-exports `pytrove` (or anything else); import helpers
  such as `safe_call` or `Number` from `pytrove` / `pytrove.typings`.
- Minimum versions raised to the first releases without known vulnerabilities:
  `pydantic>=2.14.2`, `aiohttp>=3.14.4`, and `typing-extensions>=4.1` on Python 3.10, which
  provides `Never`.
- The version is defined in `WolfTg/__init__.py` (`WolfTg.__version__`).
- Development tooling moved to `uv` (PEP 735 dependency groups, `uv.lock`), with `ruff`
  and `ty` enforced in CI and pre-commit; CI also tests the lowest and newest dependencies.

### Removed

- **Breaking:** error handlers (`error_handlers=` and `add_error_handler`); catch the exception
  with `try` / `except`.
- **Breaking:** context, both on the client (`Client(context=...)`) and on a method (`with_ctx`).
- **Breaking:** `session_args` and `session_kwargs`; use
  `session_factory=partial(AiohttpSession, limit=50)`.
- **Breaking:** `WolfTg.models` and `ApiConfig`; use `Client(base_url=...)`.
- **Breaking:** `WolfTg.typings` and the client-side checks of phone numbers, region codes and
  login codes. Values are sent as given and the API validates them, so phone numbers must
  already be in E.164 form. `phonenumbers` and `pycountry` are no longer installed.
- **Breaking:** the `WolfTg.enums` package; pass the plain value, such as `section="active"`.
- **Breaking:** the `WolfTg.types` package; import the results, `ApiObject` and `ApiType` from
  `WolfTg.methods`.
- **Breaking:** `AwaitableRunner` and `use_awaitable_runner`.
- **Breaking:** the `WolfTg.utils` package (`validators` and the `enums`, `errors` and
  `models` re-export modules).
- `WolfTg/__meta__.py`.

### Fixed

- The retry loop re-raises `TooManyRequests` when the response has no `retry_after`, or a
  non-numeric one, instead of failing with `TypeError`.
- Requests without a per-call `timeout` use the client's current `timeout` (60s by
  default), including a value set on the client after it was created; before,
  `AiohttpSession` sent them with no time limit at all.
- `InvalidResponseError` and `ResponseValidationError` now include the HTTP status (for
  example `HTTP 502: ...`), so a proxy error page during an outage is told apart from a
  malformed API response.
- An API error with unexpected values raises that error, instead of `TypeError` or `KeyError`.
- `aiohttp` no longer resends a `GET` by itself when its connection drops; buying is a
  `GET`, so a purchase could run twice.

### Security

- Retry logs and `TimeoutError` no longer include the request (the `X-API-Key`
  header and the JSON body, which can hold a `password` or `code`); they name only the API
  method.
- `RequestData`'s `repr` omits its headers and JSON body.

[Unreleased]: https://github.com/eeeob/WolfTg/compare/v0.2.1...HEAD
