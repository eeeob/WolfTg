# WolfTg

[English](README.md) | العربية

> هذه ترجمة عربية. النسخة المرجعية هي [README.md](README.md) بالإنجليزية، وهي المعتمدة عند أي اختلاف.

Python SDK الرسمي لـ **WolfTg API**.

يوفّر WolfTg واجهة بسيطة وحديثة للتعامل مع WolfTg API من تطبيقات Python. تتضمن المكتبة عميلًا متزامنًا (synchronous) وآخر غير متزامن (asynchronous)، مع نماذج طلبات typed بالكامل مبنية على Pydantic.

## الميزات

* عميل رسمي لـ WolfTg API
* واجهتان: synchronous و asynchronous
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
```bash
pip install git+https://github.com/eeeob/WolfTg.git --force-reinstall --no-deps
```
---



## البدء السريع

### العميل المتزامن

```python
from WolfTg import Client
from WolfTg.methods import GetBalance

with Client(api_key="YOUR_API_KEY") as client:
    result = client(GetBalance())
    print(result)
```

### العميل غير المتزامن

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

## الإعدادات

يمكن ضبط العميل بخيارات مخصصة مثل:

* API key
* مهلة الطلب (timeout)
* تطبيق HTTP session
* إعدادات HTTP مخصصة

راجع توثيق الـ API لمعرفة كل الخيارات المتاحة.

## التوثيق

* توثيق الـ API: https://wolf-tg.com/api/docs

## الدعم

إن واجهت خطأً أو أردت طلب ميزة، افتح issue على GitHub.

المستودع:

https://github.com/eeeob/WolfTg

## الترخيص

هذا المشروع مرخّص بموجب MIT License (أو الترخيص المرفق مع هذا المستودع).
