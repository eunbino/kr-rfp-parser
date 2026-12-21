"""Text normalization helpers shared by the extractors."""

from __future__ import annotations

import re
import unicodedata

_BULLET_RE = re.compile(r"^\s*(?:[-*•·○●▪◦]|\d{1,2}[.)]\s+|[①-⑳])\s*")
_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.。])\s+(?![0-9])|;\s*")


def normalize_text(text: str) -> str:
    """Normalize line endings, character width and invisible characters.

    NFKC folds fullwidth punctuation (：, （, ）, ％), fullwidth digits and
    parenthesised markers such as ㈜ into their ordinary forms.
    """
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = unicodedata.normalize("NFKC", text)
    text = text.replace("\u00a0", " ").replace("\u200b", "").replace("\ufeff", "")
    return text


def collapse_ws(value: str) -> str:
    return re.sub(r"\s+", " ", value).strip()


def strip_bullet(line: str) -> str:
    return _BULLET_RE.sub("", line).strip()


def split_sentences(text: str) -> list[str]:
    """Split normalized text into sentence-like units.

    Lines are split first; within a line a period ends a sentence only when
    it is followed by whitespace and a non-digit, so dates such as
    ``2026. 12. 30. 10:00`` stay in one piece.
    """
    sentences: list[str] = []
    for line in text.split("\n"):
        line = line.strip()
        if not line:
            continue
        for part in _SENTENCE_SPLIT_RE.split(line):
            part = part.strip()
            if part:
                sentences.append(part)
    return sentences


def strip_parentheticals(value: str) -> str:
    """Remove balanced (...) notes so annotations with digits do not leak in."""
    return re.sub(r"\([^()]*\)", " ", value)
