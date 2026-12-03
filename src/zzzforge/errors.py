"""Engine error hierarchy.

Two kinds of failure are kept apart on purpose:

``ValidationError``  the caller passed something the engine refuses to compute
                     (negative multiplier, missing enemy field, level 61). The
                     message names the field and suggests a fix.
``DatasetError``     the shipped data cannot satisfy the request (unknown
                     character, weapon, disc set). Messages list candidates.

Mixing them would make a 422 indistinguishable from a 404 at the HTTP layer, and
would turn a data problem into a silent wrong number.
"""

from __future__ import annotations


class ZzzForgeError(Exception):
    """Base class for every error this package raises deliberately."""


class ValidationError(ZzzForgeError, ValueError):
    """Input the engine will not compute with.

    ``field`` is the argument name, so callers can map it onto a form field or a
    JSON pointer. ``hint`` is a short, actionable suggestion.
    """

    def __init__(self, field: str, message: str, hint: str | None = None) -> None:
        self.field = field
        self.message = message
        self.hint = hint
        # The hint is deliberately kept out of str(): CLI and HTTP each present
        # it on its own line/field, and embedding it here duplicated it.
        super().__init__(f"{field}: {message}")


__all__ = ["ZzzForgeError", "ValidationError"]
