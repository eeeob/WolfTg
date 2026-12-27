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
Install the dependencies yourself first: `pydantic`, `aiohttp[speedups]`, `pytrove`, and `typing-extensions` on Python 3.10.
```bash
pip install git+https://github.com/eeeob/WolfTg.git --force-reinstall --no-deps
```
---



## Quick Start

```python
import asyncio

from WolfTg import Client
from WolfTg.methods import UserGetBalance


async def main():
    async with Client(api_key="YOUR_API_KEY") as client:
        result = await client(UserGetBalance())
        print(result)


asyncio.run(main())
```

### From synchronous code

The client is async-only. From synchronous code, run the calls inside `asyncio.run`:

```python
import asyncio

from WolfTg import Client
from WolfTg.methods import UserGetBalance


async def get_balance():
    async with Client(api_key="YOUR_API_KEY") as client:
        return await client(UserGetBalance())


result = asyncio.run(get_balance())
```

## Configuration

`timeout`, `retries`, `sleep_threshold` and `retry_delay` are set on the client, and can be
overridden per call. `session_factory` takes the session class; to set the options of the
session itself, wrap it in `functools.partial`:

```python
from functools import partial

from WolfTg import Client
from WolfTg.session import AiohttpSession

client = Client(
    api_key="YOUR_API_KEY",
    timeout=30,  # seconds per attempt (default 60); None waits with no limit
    retries=3,  # attempts per request in total (default 1: never retry)
    sleep_threshold=60,  # longest rate-limit wait to sleep through (default 60)
    retry_delay=5,  # seconds to wait after a server or connection error (default 5)
    # aiohttp connection pool size (default 100)
    session_factory=partial(AiohttpSession, limit=50),
)

result = await client(UserGetBalance(), timeout=10)  # overrides the client
```

With `retries` above 1, only these failures are retried:

| Failure | Wait before the next attempt |
|---|---|
| `TooManyRequests` | what the API asks for; raised at once if above `sleep_threshold` |
| `INTERNAL_SERVER_ERROR`, `API_UNAVAILABLE` | `retry_delay` |
| `ConnectionFailedError` (the connection never opened) | `retry_delay` |

Anything else is raised at once. A timeout, a dropped connection or an unknown error (a proxy's
502 page, say) is never sent again, because the server may already have run the request.

A different transport can be plugged in the same way: a subclass of `WolfTg.session.Session` that
implements `make_request`.

## Errors

Every API error is a subclass of `WolfTg.errors.ApiError`, named after its error id. The values the API sends
with it are in `parameters`, typed per error:

```python
from WolfTg.errors import ApiError, InsufficientBalance, TooManyRequests
from WolfTg.methods import TgAccountBuy

try:
    await client(TgAccountBuy(region_code="us", section="active"))
except InsufficientBalance:
    ...
except TooManyRequests as e:
    print(e.parameters.retry_after)
except ApiError as e:
    print(e.error_id, e.message)
```

## Documentation

* API Documentation: https://wolf-tg.com/api/docs

## Support

If you encounter a bug or would like to request a feature, please open an issue on GitHub.

Repository:

https://github.com/eeeob/WolfTg

## License

This project is licensed under the MIT License; see [LICENSE](https://github.com/eeeob/WolfTg/blob/main/LICENSE).
