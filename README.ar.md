# WolfTg

[English](README.md) | العربية

> هذه ترجمة عربية. النسخة المرجعية هي [README.md](README.md) بالإنجليزية، وهي المعتمدة عند أي اختلاف.

Python SDK الرسمي لـ **WolfTg API**.

يوفّر WolfTg واجهة بسيطة وحديثة للتعامل مع WolfTg API من تطبيقات Python. توفّر المكتبة عميلًا غير متزامن (`asyncio`، مبنيًا على `aiohttp`)، مع نماذج طلبات typed بالكامل مبنية على Pydantic.

## الميزات

* عميل رسمي لـ WolfTg API
* واجهة غير متزامنة (`asyncio`، مبنية على `aiohttp`)
* نماذج طلبات type-safe
* تحقق مدمج من الطلبات عبر Pydantic
* HTTP sessions قابلة للتخصيص
* Connection pooling
* سهولة الدمج في مشاريع Python القائمة

## المتطلبات

* Python 3.10 أو أحدث

## التثبيت

```bash
pip install WolfTg
```

لأحدث التحديثات مباشرة من GitHub (غير مرتبطة بإصدار منشور):

```bash
pip install git+https://github.com/eeeob/WolfTg.git --force-reinstall
```
### 🔹 بدون التبعيات
ثبّت التبعيات بنفسك أولًا: `pydantic` و `aiohttp[speedups]` و `pytrove`، و `typing-extensions` على Python 3.10.
```bash
pip install git+https://github.com/eeeob/WolfTg.git --force-reinstall --no-deps
```
---



## البدء السريع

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

### من كود متزامن

العميل غير متزامن فقط. من كود متزامن، شغّل الاستدعاءات داخل `asyncio.run`:

```python
import asyncio

from WolfTg import Client
from WolfTg.methods import UserGetBalance


async def get_balance():
    async with Client(api_key="YOUR_API_KEY") as client:
        return await client(UserGetBalance())


result = asyncio.run(get_balance())
```

## الإعدادات

تُضبط `timeout` و`retries` و`sleep_threshold` و`retry_delay` في العميل، ويمكن تغييرها لكل استدعاء.
يستقبل `session_factory` كلاس الـ session؛ ولضبط خيارات الـ session نفسها استخدم `functools.partial`:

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

إذا كانت `retries` أكبر من 1، تُعاد المحاولة في هذه الحالات فقط:

| الخطأ | الانتظار قبل المحاولة التالية |
|---|---|
| `TooManyRequests` | المدة التي يطلبها الـ API؛ ويُرفع فورًا إن تجاوزت `sleep_threshold` |
| `INTERNAL_SERVER_ERROR` و `API_UNAVAILABLE` | `retry_delay` |
| `ConnectionFailedError` (لم يُفتح الاتصال أصلًا) | `retry_delay` |

أي خطأ آخر يُرفع فورًا. لا يُعاد إرسال الطلب بعد timeout أو انقطاع الاتصال أو خطأ غير معروف (مثل صفحة 502
من proxy)، لأن الخادم قد يكون نفّذه.

يمكن استخدام transport آخر بالطريقة نفسها: subclass من `WolfTg.session.Session` ينفّذ `make_request`.

## الأخطاء

كل خطأ من الـ API هو subclass من `WolfTg.errors.ApiError`، واسمه مأخوذ من الـ id الخاص به.
القيم التي يرسلها الـ API معه موجودة في `parameters`، بنوع محدد لكل خطأ:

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

## التوثيق

* توثيق الـ API: https://wolf-tg.com/api/docs

## الدعم

إن واجهت خطأً أو أردت طلب ميزة، افتح issue على GitHub.

المستودع:

https://github.com/eeeob/WolfTg

## الترخيص

هذا المشروع مرخّص بموجب MIT License؛ انظر [LICENSE](https://github.com/eeeob/WolfTg/blob/main/LICENSE).
