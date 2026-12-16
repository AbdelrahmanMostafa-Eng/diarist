"""Local input warnings and authenticated label selection."""

from __future__ import annotations

import math
import re
from collections import Counter

from .errors import ValidationError
from .models import SENSITIVITY_LEVELS, Memory


class SecretDetectedError(ValidationError):
    """A strict write was refused before opening the vault."""


_PATTERNS = {
    "private key": re.compile(r"-----BEGIN (?:[A-Z0-9-]+ ){0,4}PRIVATE KEY(?: BLOCK)?-----"),
    "GitHub token": re.compile(r"(?:ghp_|github_pat_)[A-Za-z0-9_]{16,}", re.I),
    "Slack token": re.compile(r"xox[bp]-[A-Za-z0-9-]{12,}", re.I),
}
_TOKEN = re.compile(r"[A-Za-z0-9_+/-]{40,}")
_DIGEST = re.compile(r"[0-9a-fA-F]+")


def _random_looking(value: str) -> bool:
    if len(value) in (40, 56, 64, 96, 128) and _DIGEST.fullmatch(value):
        return False
    counts = Counter(value)
    return -sum(n / len(value) * math.log2(n / len(value)) for n in counts.values()) >= 4.6


def guard(memory: Memory, mode: str) -> tuple[str, ...]:
    """Return category names only. Never include input text in diagnostics."""
    if mode == "off":
        return ()
    if mode not in ("warn", "strict"):
        raise ValidationError("Secret guard must be off, warn or strict")
    fields = (memory.content, memory.source or "", *memory.tags)
    matches = [
        name for name, pattern in _PATTERNS.items() if any(pattern.search(v) for v in fields)
    ]
    if any(_random_looking(m[0]) for v in fields for m in _TOKEN.finditer(v)):
        matches.append("high-entropy string")
    if matches and mode == "strict":
        raise SecretDetectedError("Possible secret refused: " + ", ".join(matches))
    return tuple(matches)


def allowed_levels(ceiling: str | None) -> tuple[str, ...]:
    if ceiling is None:
        return SENSITIVITY_LEVELS
    if ceiling not in SENSITIVITY_LEVELS:
        raise ValidationError("Unknown sensitivity ceiling")
    return SENSITIVITY_LEVELS[: SENSITIVITY_LEVELS.index(ceiling) + 1]
