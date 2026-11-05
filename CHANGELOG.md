# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added

- Per-call error handlers (`client(method, error_handlers=...)`) and method-scoped handlers
  (`add_error_handler(exc_type, handler, methods=...)`, or a dict of method types to handlers
  in `error_handlers=`).
- `py.typed` marker, so type checkers use the package's inline annotations.
- Methods, types and enums are now generated from the API schema by `compiler/`,
  like the exceptions already were.
- `GetSellAccountStat` method, returning `GetSellAccountStatResult`.
- `GetBuySessionsOrderResult` (a `BuySessionsResult` subclass), now returned by
  `GetBuySessionsOrder`.

### Changed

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
  `WolfTg.base_session` are replaced by `WolfTg.client` (`Client` and the error-handler types)
  and `WolfTg.session` (`Session`, the base with the retry loop, and `AiohttpSession`). Error
  handlers may still be plain functions or coroutines; plain ones run in a worker thread.
- **Breaking:** `requests` is no longer a dependency.
- **Breaking:** `Session.check_response` is removed; responses are parsed directly in the
  event loop instead of a worker thread, since the bodies are small.
- **Breaking:** `Session.make_request` always receives a number as `timeout`: `Session`
  resolves the default from its own `timeout`, so a custom transport no longer handles `None`.
- **Breaking:** a request that times out is no longer sent again, since the server may
  already have run it (a purchase, say); `retries` now applies to short rate limits only.
  When the last attempt is still rate limited, `TooManyRequests` is raised instead of
  `TimeoutError`.
- **Breaking:** WolfTg no longer re-exports `pytrove` (or anything else); import helpers
  such as `safe_call` or `Number` from `pytrove` / `pytrove.typings`.
- **Breaking:** `WolfTg.typings` now holds the validated field types `ValidPhoneNumber`,
  `ValidRegionCode` and `ValidTgOtpCode` instead of `Number`, `PhoneNumber`, `RegionCode`
  and `OtpCode`; use `pytrove.typings.Number` for `Number`.
- **Breaking:** `UserBalanceType` is renamed to `BalanceType`.
- **Breaking:** `GetCountryInfoResult.qtys` is removed; the stock of each section is in
  `buy_options[section].qty`.
- **Breaking:** `sell_options[...].checking_time` is an `int` instead of a number.
- **Breaking:** methods, types and enums live in one module per class; the
  `WolfTg.methods.buy` / `.sell` / `.others`, `WolfTg.types.buy` / `.sell` / `.others`,
  `WolfTg.enums.others` and `WolfTg.enums.account_and_session` modules are gone. Import
  from `WolfTg.methods`, `WolfTg.types` and `WolfTg.enums`.
- Minimum versions raised to the first releases without known vulnerabilities:
  `pydantic>=2.14.2`, `aiohttp>=3.14.4`, and `typing-extensions>=4.1` on Python 3.10, which
  provides `Never`.
- `SellAccount.section` is optional.
- The version is defined in `WolfTg/__init__.py` (`WolfTg.__version__`).
- Development tooling moved to `uv` (PEP 735 dependency groups, `uv.lock`), with `ruff`
  and `ty` enforced in CI and pre-commit; CI also tests the lowest and newest dependencies.

### Removed

- **Breaking:** `AwaitableRunner` and `use_awaitable_runner`.
- **Breaking:** the `WolfTg.utils` package (`validators` and the `enums`, `errors` and
  `models` re-export modules).
- **Breaking:** exceptions no longer returned by the API: `InvalidRequester`,
  `InvalidSection`, `MaxGetCodeAttemptsExceeded`, `UserApiKeyInvalid`.
- `WolfTg/__meta__.py`.

### Fixed

- The retry loop re-raises `TooManyRequests` when the response has no `retry_after`, or a
  non-numeric one, instead of failing with `TypeError`.
- Requests without a per-call `timeout` use the session's current `timeout` (60s by
  default), including a value set on the session after it was created; before,
  `AiohttpSession` sent them with no time limit at all.
- `InvalidResponseError` and `ResponseValidationError` now include the HTTP status (for
  example `HTTP 502: ...`), so a proxy error page during an outage is told apart from a
  malformed API response. Their `value` is now that text instead of the parser exception,
  which stays available as `__cause__`.
- An API error whose value does not fit its message template (for example `null` instead
  of `{"attempts": ..., "seconds": ...}`) raises that error, instead of `TypeError` or
  `KeyError`.

### Security

- Retry logs and `TimeoutError` no longer include the request (the `X-API-Key`
  header and the JSON body, which can hold a `password` or `code`); they name only the API
  method.
- `RequestData`'s `repr` omits its headers and JSON body.

[Unreleased]: https://github.com/eeeob/WolfTg/compare/v0.2.1...HEAD
