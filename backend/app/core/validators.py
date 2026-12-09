"""Reusable field types for Pydantic schemas."""

import re
from typing import Annotated

from pydantic import AfterValidator, Field

_PASSWORD_RULES = [
    (re.compile(r"[A-Z]"), "an uppercase letter"),
    (re.compile(r"[a-z]"), "a lowercase letter"),
    (re.compile(r"\d"), "a number"),
    (re.compile(r"[^A-Za-z0-9]"), "a special character"),
]


def _check_password(value: str) -> str:
    """SRS SEC-AUTH-002 / FR-002: min 8 chars, upper, lower, number, special character."""
    missing = [label for pattern, label in _PASSWORD_RULES if not pattern.search(value)]
    if missing:
        raise ValueError("Password needs " + ", ".join(missing))
    return value


StrongPassword = Annotated[
    str, Field(min_length=8, max_length=128), AfterValidator(_check_password)
]

PersonName = Annotated[
    str,
    Field(min_length=1, max_length=100, pattern=r"^[^\d<>{}]+$", examples=["Priya"]),
]
