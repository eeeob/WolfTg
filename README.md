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
