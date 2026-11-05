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
ثبّت التبعيات بنفسك أولًا: `pydantic` و `aiohttp[speedups]` و `pytrove[country,phone]`، و `typing-extensions` على Python 3.10.
```bash
pip install git+https://github.com/eeeob/WolfTg.git --force-reinstall --no-deps
```
---



## البدء السريع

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

### من كود متزامن

العميل غير متزامن فقط. من كود متزامن، شغّل الاستدعاءات داخل `asyncio.run`:

```python
import asyncio

from WolfTg import Client
from WolfTg.methods import GetBalance


async def get_balance():
    async with Client(api_key="YOUR_API_KEY") as client:
        return await client(GetBalance())


result = asyncio.run(get_balance())
```

## الإعدادات

القيم الافتراضية للـ session تُمرَّر في `session_kwargs`، ويمكن تغيير `timeout` و`retries` و`sleep_threshold` لكل استدعاء:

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

`retries` يخص الـ rate limit فقط (HTTP 420). الطلب الذي ينتهي بـ timeout لا يُرسل مرة ثانية، لأن الخادم قد يكون نفّذه.

يمكن استخدام transport آخر عبر `session_factory=`: subclass من `WolfTg.session.Session` ينفّذ `make_request`.

## الأخطاء

كل خطأ من الـ API هو subclass من `WolfTg.errors.ApiError`، واسمه مأخوذ من `error_id`:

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

يمكن أيضاً تسجيل handlers على العميل. تُشغَّل ثم يُعاد رفع الخطأ:

```python
async def log_error(error, client, method):
    print(type(method).__name__, error)


client = Client(api_key="YOUR_API_KEY", error_handlers={ApiError: log_error})
```

## التوثيق

* توثيق الـ API: https://wolf-tg.com/api/docs

## الدعم

إن واجهت خطأً أو أردت طلب ميزة، افتح issue على GitHub.

المستودع:

https://github.com/eeeob/WolfTg

## الترخيص

هذا المشروع مرخّص بموجب MIT License؛ انظر [LICENSE](https://github.com/eeeob/WolfTg/blob/main/LICENSE).
