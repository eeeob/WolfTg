# المساهمة في WolfTg

> هذه ترجمة عربية. النسخة المرجعية هي [CONTRIBUTING.md](CONTRIBUTING.md) بالإنجليزية، وهي المعتمدة عند أي اختلاف.

شكرًا لمساعدتك في تحسين WolfTg. يشرح هذا الدليل تجهيز البيئة المحلية، والفحوص التي يجب أن يجتازها
كل pull request، والقواعد الخاصة بهذا المستودع.

## تجهيز البيئة

يستخدم WolfTg أداة [uv](https://docs.astral.sh/uv/). يلزم Python 3.10 أو أحدث.

```bash
uv sync                     # or: make install
uv run pre-commit install   # run ruff and ty before every commit
```

يثبّت `uv sync` الحزمة بوضع editable مع مجموعة التبعيات `dev` (أي `test` و `lint`).

## الفحوص قبل الـ pull request

يشغّل الـ CI كل هذه الفحوص، ويرفض أي فشل فيها. بجانب كل هدف `make` أمر `uv` المباشر المقابل له،
للأنظمة التي لا يتوفر فيها `make`.

| الفحص | `make` | الأمر المباشر |
|---|---|---|
| Lint | `make lint` | `uv run --locked ruff check .` و `uv run --locked ruff format --check .` |
| إصلاح تلقائي | `make format` | `uv run ruff format .` و `uv run ruff check --fix .` |
| الأنواع | `make typecheck` | `uv run --locked ty check` |
| الاختبارات | `make test` | `uv run --locked python -m pytest -q` |
| كل ما سبق | `make check` | |
| أقدم التبعيات | `make test-floor` | `uv run --python 3.10 --isolated --resolution lowest-direct --group test python -m pytest -q` |
| أحدث التبعيات | `make test-ceil` | `uv run --python 3.14 --isolated --upgrade --group test python -m pytest -q` |

يجب أن يخرج `ruff` و `ty` بلا أي تشخيص.

## الكود المولّد

هذه الملفات مولّدة من WolfTg API، ولا تُعدَّل يدويًا أبدًا:

- `WolfTg/methods/` و `WolfTg/types/` و `WolfTg/enums/` (ما عدا `base.py`)
- `WolfTg/errors/exceptions/`

تبدأ هذه الملفات بالسطر `# This file is auto-generated`. لتغييرها، عدّل المولّد في `compiler/`
ثم أعد التوليد:

```bash
uv run python compiler/compiler.py           # fetch the live API schema and errors, then generate
uv run python compiler/schema/compiler.py    # offline, from compiler/schema/source.json
uv run python compiler/errors/compiler.py    # offline, from compiler/errors/source.json
```

يشغّل `make regen` المولّدين offline. الملفات `compiler/*/source.json` تُجلب من الـ API؛ لا تعدّلها
يدويًا. ضع تغيير المولّد والملفات المعاد توليدها في commit واحد.

## الاختبارات

- تستخدم الاختبارات `pytest` مع `FakeSession` الموجود في `tests/conftest.py`، ولا تتصل بالشبكة أبدًا.
- لا تضع API key حقيقيًا في الاختبارات أو الكود. استخدم `"K"`.

## قواعد الكود

- الـ logging: `logging.getLogger(__name__)`، ووسائط بصيغة `%`، ورسائل بالإنجليزية، وبلا handlers.
- لا تضع بيانات الطلب أو كلمات المرور أو رموز التحقق أو الـ headers في رسائل الـ logs أو الـ exceptions.
- حلقتا الـ retry في `WolfTg/synchronous/session/session.py` و
  `WolfTg/asynchronous/session/session.py` تتغيران معًا دائمًا.
- استورد الأسماء الخارجية (`pytrove` والمكتبة القياسية) من مكتبتها مباشرة؛ WolfTg لا يعيد تصديرها.
- يجب أن يعمل الكود على Python 3.10 (`ruff` يستهدف `py310`).

## سجل التغييرات

أضف مدخلًا قصيرًا موجّهًا للمستخدم تحت `## [Unreleased]` في [CHANGELOG.md](CHANGELOG.md) لكل
تغيير يلاحظه المستخدمون. علّم التغييرات الكاسرة بـ **Breaking:**.

## الإصدار

1. ارفع `__version__` في `WolfTg/__init__.py` (Semantic Versioning).
2. في [CHANGELOG.md](CHANGELOG.md)، انقل مدخلات `Unreleased` إلى قسم جديد
   `## [X.Y.Z] - YYYY-MM-DD` وحدّث الروابط في آخر الملف.
3. أنشئ الـ commit، ثم ادفع tag باسم `vX.Y.Z`. يبني الـ CI الحزمة بـ `uv build`، وينشرها على PyPI
   (trusted publishing)، وينشئ GitHub release يشير إلى `CHANGELOG.md` عند ذلك الـ tag.
