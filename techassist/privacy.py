"""Redaction: remove anything that looks like a password, Duo code or SJSU ID.

Intake runs `redact()` on every student message before it enters the graph, so the raw
text never reaches the model, the checkpointer, a ticket, or a log. The kinds it removed
are returned so the UI can tell the student what was taken out.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

# Words that describe a password rather than state one ("my password is expired").
_NOT_A_SECRET = (
    "not", "wrong", "incorrect", "invalid", "expired", "correct", "right", "the", "my", "a",
    "an", "too", "still", "being", "locked", "reset", "changed", "empty", "blank", "missing",
    "required", "case", "different", "same", "new", "old", "no", "now", "also", "just",
)
_PASSWORD = re.compile(
    r"(?i)\b(pass(?:word|code|phrase)|pwd?)\b"  # the keyword
    r"(\s*(?:is|was|=|:)\s*)"  # "is", "was", "=", ":"
    rf"(?!(?:{'|'.join(_NOT_A_SECRET)})\b)"  # ...not followed by a describing word
    r"(?!\[password removed\])"  # ...or by an earlier redaction
    # The value: quoted, or everything up to the next space. Trailing punctuation goes too,
    # since it may be part of the password ("Sp4rtan!"); over-redacting is the safe side.
    r"(\"[^\"]*\"|'[^']*'|\S+)"
)
# Nine digits, optionally grouped 3-3-3 with one kind of separator.
_SJSU_ID = re.compile(r"(?<!\d)\d{3}([ -]?)\d{3}\1\d{3}(?!\d)")
# Six digits, optionally 3 + 3 with a space (how Duo shows passcodes).
_DUO_CODE = re.compile(r"(?<!\d)\d{3} ?\d{3}(?!\d)")

# Applied in this order: a password made of digits is called a password, and an ID is
# removed before its first six digits could be mistaken for a Duo code.
_RULES = (
    ("password", _PASSWORD, lambda m: f"{m.group(1)}{m.group(2)}[password removed]"),
    ("SJSU ID", _SJSU_ID, lambda m: "[SJSU ID removed]"),
    ("Duo code", _DUO_CODE, lambda m: "[Duo code removed]"),
)


@dataclass(frozen=True)
class Redaction:
    text: str
    kinds: list[str] = field(default_factory=list)


def redact(text: str | None) -> Redaction:
    """The text with secrets replaced by a label, and which kinds were found."""
    cleaned = text or ""
    kinds: list[str] = []
    for kind, pattern, replacement in _RULES:
        cleaned, count = pattern.subn(replacement, cleaned)
        if count:
            kinds.append(kind)
    return Redaction(cleaned, kinds)
