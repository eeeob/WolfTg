# المساهمة في WolfTg

> هذه ترجمة عربية. النسخة المرجعية هي [CONTRIBUTING.md](CONTRIBUTING.md) بالإنجليزية، وهي المعتمدة عند أي اختلاف.

شكرًا لمساعدتك في تحسين WolfTg. يشرح هذا الدليل تجهيز البيئة المحلية، والفحوص التي يجب أن يجتازها
كل pull request، والقواعد الخاصة بهذا المستودع.

## تجهيز البيئة

يستخدم WolfTg أداة [uv](https://docs.astral.sh/uv/). يلزم Python 3.10 أو أحدث.

```bash
uv sync --all-extras                                # or: make sync
uv run --locked --all-extras pre-commit install     # or: make hooks (ruff and ty before each commit)
```

يثبّت `uv sync --all-extras` الحزمة بوضع editable مع كل الـ extras (أي `sync` الذي يجلب `requests`)
ومجموعة التبعيات `dev` (أي `test` و `lint`). أما `uv sync` (أو `make sync-minimal`) فيستبعد
الـ extras، تمامًا مثل `pip install WolfTg`: يعمل فيه العميل غير المتزامن وحده. هذه الخطوة يحتاجها
المحرر أو الـ REPL فقط؛ كل أهداف `make` الأخرى تزامن البيئة بنفسها.

## الفحوص قبل الـ pull request

يشغّل الـ CI كل هذه الفحوص، ويرفض أي فشل فيها. بجانب كل هدف `make` أمر `uv` المباشر المقابل له،
للأنظمة التي لا يتوفر فيها `make`.

| الفحص | `make` | الأمر المباشر |
|---|---|---|
| Lint | `make lint` | `uv run --locked --all-extras ruff check .` و `uv run --locked --all-extras ruff format --check .` |
| إصلاح تلقائي | `make format` | `uv run --locked --all-extras ruff format .` و `uv run --locked --all-extras ruff check --fix .` |
| الأنواع | `make typecheck` | `uv run --locked --all-extras ty check` |
| الاختبارات | `make test` | `uv run --locked --all-extras python -m pytest -q` |
| كل ما سبق | `make check` | |
| الاختبارات بلا extras | `make test-minimal` | `uv run --locked --isolated --no-dev --group test python -c "import WolfTg"` و `uv run --locked --isolated --no-dev --group test python -m pytest -q` |
| أقدم التبعيات | `make test-floor` | `uv run --python 3.10 --isolated --resolution lowest-direct --all-extras --group test python -m pytest -q` |
| أحدث التبعيات | `make test-ceil` | `uv run --python 3.14 --isolated --upgrade --all-extras --group test python -m pytest -q` |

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

- يطابق `tests/` بنية المكتبة في مجلدات (`client/` و `session/` و `synchronous/`
  و `asynchronous/` و `errors/` و `methods/` و `models/` و `enums/` و `typings/` و `compiler/`
  و `package/`). لا يوجد `__init__.py`: يعمل pytest بـ `--import-mode=importlib`، لذا يمكن أن
  تتكرر أسماء ملفات الاختبار بين المجلدات.
- الـ fakes والردود الجاهزة المشتركة (`FakeSession` و `FakeAsyncSession` و `OK_BODY`
  و `ERR_BODY` و `rate_limited_body` و `needs_sync`) موجودة في `tests/support.py`؛ استوردها
  بـ `from support import ...`. أما الـ fixtures `sync_factory` و `async_factory` ففي
  `tests/conftest.py`. لا تتصل الاختبارات بالشبكة أبدًا.
- الاختبار الذي يحتاج `requests` (الـ extra المسمّى `sync`) يُعلَّم بـ `@needs_sync` أو يتخطى
  نفسه بنفسه، لذا ينجح `make test-minimal` بلا extras.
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

1. ارفع `__version__` في `WolfTg/__init__.py` (Semantic Versioning). يطبع `make version`
   (`uv run --no-project --with hatchling hatchling version`) الإصدار الذي سيستخدمه البناء.
2. في [CHANGELOG.md](CHANGELOG.md)، انقل مدخلات `Unreleased` إلى قسم جديد
   `## [X.Y.Z] - YYYY-MM-DD` وحدّث الروابط في آخر الملف.
3. أنشئ الـ commit، ثم ادفع tag باسم `vX.Y.Z`. يبني الـ CI الحزمة بـ `uv build`، وينشرها على PyPI
   (trusted publishing)، وينشئ GitHub release يشير إلى `CHANGELOG.md` عند ذلك الـ tag.
