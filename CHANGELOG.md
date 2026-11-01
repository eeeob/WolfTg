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
- **Breaking:** `WolfTg.utils` no longer re-exports `pytrove` (or anything else);
  import helpers such as `safe_call` or `Number` from `pytrove` / `pytrove.typings`.
  `WolfTg.utils.typings` keeps only the `Valid*` types.
- **Breaking:** `UserBalanceType` is renamed to `BalanceType`.
- **Breaking:** `GetCountryInfoResult.qtys` is removed; the stock of each section is in
  `buy_options[section].qty`.
- **Breaking:** `sell_options[...].checking_time` is an `int` instead of a number.
- **Breaking:** methods, types and enums live in one module per class; the
  `WolfTg.methods.buy` / `.sell` / `.others`, `WolfTg.types.buy` / `.sell` / `.others`,
  `WolfTg.enums.others` and `WolfTg.enums.account_and_session` modules are gone. Import
  from `WolfTg.methods`, `WolfTg.types` and `WolfTg.enums`.
- **Breaking:** phone numbers are validated but no longer normalized to E.164; they are
  sent as given.
- `SellAccount.section` is optional.
- The version is defined in `WolfTg/__init__.py` (`WolfTg.__version__`).
- Development tooling moved to `uv` (PEP 735 dependency groups, `uv.lock`), with `ruff`
  and `ty` enforced in CI and pre-commit; CI also tests the lowest and newest dependencies.

### Removed

- **Breaking:** `WolfTg.utils.validators` and the `WolfTg.utils.enums`, `.errors` and
  `.models` re-export modules.
- **Breaking:** the `WolfTg.typings` module. Use `pytrove.typings.Number` instead of
  `Number`, and `WolfTg.utils.typings.ValidPhoneNumber`, `ValidRegionCode` and
  `ValidTgOtpCode` instead of `PhoneNumber`, `RegionCode` and `OtpCode`.
- **Breaking:** exceptions no longer returned by the API: `InvalidRequester`,
  `InvalidSection`, `MaxGetCodeAttemptsExceeded`, `UserApiKeyInvalid`.
- `WolfTg/__meta__.py`.

### Fixed

- The async retry loop re-raises `TooManyRequests` when the response has no `retry_after`,
  like the sync loop, instead of failing with `TypeError`.

[Unreleased]: https://github.com/eeeob/WolfTg/compare/v0.2.1...HEAD
