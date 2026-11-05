# WolfTg

English | [العربية](https://github.com/eeeob/WolfTg/blob/main/README.ar.md)

Official Python SDK for the **WolfTg API**.

WolfTg provides a simple and modern interface for interacting with the WolfTg API from Python applications. The library provides an asynchronous client (`asyncio`, built on `aiohttp`) with fully typed request models powered by Pydantic.

## Features

* Official WolfTg API client
* Asynchronous interface (`asyncio`, built on `aiohttp`)
* Type-safe request models
* Built-in request validation using Pydantic
* Configurable HTTP sessions
* Connection pooling
* Easy integration into existing Python projects

## Requirements

* Python 3.10 or newer

## Installation

```bash
pip install WolfTg
```

For the latest updates directly from GitHub (not tied to a released version):

```bash
pip install git+https://github.com/eeeob/WolfTg.git --force-reinstall
```
### 🔹 Without Deps
Install the dependencies yourself first: `pydantic`, `aiohttp[speedups]`, `pytrove[country,phone]`, and `typing-extensions` on Python 3.10.
```bash
pip install git+https://github.com/eeeob/WolfTg.git --force-reinstall --no-deps
```
---



## Quick Start

```python
import asyncio

from WolfTg import Client
from WolfTg.methods import GetBalance


async def main():
    async with Client(api_key="YOUR_API_KEY") as client:
        result = await client(GetBalance())
        print(result)


asyncio.run(main())
```

### From synchronous code

The client is async-only. From synchronous code, run the calls inside `asyncio.run`:

```python
import asyncio

from WolfTg import Client
from WolfTg.methods import GetBalance


async def get_balance():
    async with Client(api_key="YOUR_API_KEY") as client:
        return await client(GetBalance())


result = asyncio.run(get_balance())
```

## Configuration

Session defaults go in `session_kwargs`; `timeout`, `retries` and `sleep_threshold` can also be
set per call:

```python
client = Client(
    api_key="YOUR_API_KEY",
    session_kwargs={
        "timeout": 30,  # seconds per request (default 60)
        "retries": 3,  # attempts on a short rate limit (default 1)
        "sleep_threshold": 60,  # longest rate-limit wait to sleep through (default 60)
        "limit": 50,  # aiohttp connection pool size (default 100)
    },
)

result = await client(GetBalance(), timeout=10)  # overrides the session default
```

`retries` only applies to rate limits (HTTP 420). A request that times out is never sent again,
because the server may already have run it.

A different transport can be plugged in with `session_factory=`: a subclass of
`WolfTg.session.Session` that implements `make_request`.

## Errors

Every API error is a subclass of `WolfTg.errors.ApiError`, named after its `error_id`:

```python
from WolfTg.enums import AccountSection
from WolfTg.errors import ApiError, InsufficientBalance
from WolfTg.methods import BuyAccount

try:
    await client(BuyAccount(country_code="us", section=AccountSection.ACTIVE))
except InsufficientBalance:
    ...
except ApiError as e:
    print(e)
```

Handlers can also be registered on the client. They run, and then the exception is raised
again:

```python
async def log_error(error, client, method):
    print(type(method).__name__, error)


client = Client(api_key="YOUR_API_KEY", error_handlers={ApiError: log_error})
```

## Documentation

* API Documentation: https://wolf-tg.com/api/docs

## Support

If you encounter a bug or would like to request a feature, please open an issue on GitHub.

Repository:

https://github.com/eeeob/WolfTg

## License

This project is licensed under the MIT License; see [LICENSE](https://github.com/eeeob/WolfTg/blob/main/LICENSE).
