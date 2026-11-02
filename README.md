# WolfTg

English | [العربية](https://github.com/eeeob/WolfTg/blob/main/README.ar.md)

Official Python SDK for the **WolfTg API**.

WolfTg provides a simple and modern interface for interacting with the WolfTg API from Python applications. The library includes both synchronous and asynchronous clients with fully typed request models powered by Pydantic.

## Features

* Official WolfTg API client
* Synchronous and asynchronous interfaces
* Type-safe request models
* Built-in request validation using Pydantic
* Configurable HTTP sessions
* Connection pooling
* Easy integration into existing Python projects

## Requirements

* Python 3.10 or newer

## Installation

The base install is the asynchronous client (`AsyncClient`, built on `aiohttp`):

```bash
pip install WolfTg
```

The synchronous `Client` uses `requests` by default, which comes with the `sync` extra:

```bash
pip install "WolfTg[sync]"
```

For the latest updates directly from GitHub (not tied to a released version):

```bash
pip install git+https://github.com/eeeob/WolfTg.git --force-reinstall
pip install "WolfTg[sync] @ git+https://github.com/eeeob/WolfTg.git" --force-reinstall  # with the sync extra
```
### 🔹 Without Deps
Install the dependencies yourself first: `pydantic`, `aiohttp[speedups]`, `pytrove[country,phone]`, `typing-extensions` on Python 3.10, and `requests` only for the synchronous `Client`.
```bash
pip install git+https://github.com/eeeob/WolfTg.git --force-reinstall --no-deps
```
---



## Quick Start

### Synchronous Client

Requires the `sync` extra (`pip install "WolfTg[sync]"`). Without it, `import WolfTg` still works, but creating a `Client` without a custom `session_factory` raises `ImportError` naming the extra.

```python
from WolfTg import Client
from WolfTg.methods import GetBalance

with Client(api_key="YOUR_API_KEY") as client:
    result = client(GetBalance())
    print(result)
```

### Asynchronous Client

```python
import asyncio

from WolfTg import AsyncClient
from WolfTg.methods import GetBalance


async def main():
    client = AsyncClient(api_key="YOUR_API_KEY")

    await client.start()

    try:
        result = await client(GetBalance())
        print(result)
    finally:
        await client.stop()


asyncio.run(main())
```

## Configuration

The client can be configured with custom options such as:

* API key
* Request timeout
* HTTP session implementation
* Custom HTTP settings

Refer to the API documentation for all available options.

## Documentation

* API Documentation: https://wolf-tg.com/api/docs

## Support

If you encounter a bug or would like to request a feature, please open an issue on GitHub.

Repository:

https://github.com/eeeob/WolfTg

## License

This project is licensed under the MIT License (or the license included with this repository).
