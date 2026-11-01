"""`StrEnum` base for the generated enums."""

from __future__ import annotations as _annotations

import sys

# StrEnum موجود في enum القياسية منذ 3.11؛ في 3.10 نعرّف بديلاً بنفس سلوكه.
if sys.version_info >= (3, 11):
    from enum import StrEnum
else:
    from enum import Enum
    from typing import Any

    class StrEnum(str, Enum):
        """Backport of `enum.StrEnum` for Python 3.10: members are strings, `auto()` is the lowercase name."""

        @staticmethod
        def _generate_next_value_(name: str, start: int, count: int, last_values: list[Any]) -> str:
            """Return the lowercase member name as the value of an `auto()` member.

            Args:
                name: The member's name.
                start: Unused; part of the `Enum` hook signature.
                count: Unused; part of the `Enum` hook signature.
                last_values: Unused; part of the `Enum` hook signature.

            Returns:
                `name` in lowercase.
            """
            del start, count, last_values  # The hook passes them; only the name decides.
            return name.lower()

        __str__ = str.__str__

        # typeshed makes `format_spec` positional-only in `str.__format__` but names it in
        # `Enum.__format__`, so `ty` sees the alias as an incompatible override.
        __format__ = str.__format__  # ty: ignore[invalid-method-override]


# فارغ عمداً: StrEnum أساس داخلي للـ enums المولّدة، ولا يُصدَّر من WolfTg.enums.
__all__ = ()
