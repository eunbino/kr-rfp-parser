"""KONEPS industry code extraction (licence requirements)."""

from __future__ import annotations

import re

from .models import RequiredLicense

_INDUSTRY_SUFFIXES = (
    "사업자",
    "공사업",
    "용역업",
    "설계업",
    "감리업",
    "제조업",
    "개발업",
    "서비스업",
    "업",
)

_STOP_ENDINGS = ("년", "월", "일", "회", "차", "호", "명", "원", "점", "개")
_GENERIC_NAMES = frozenset({"사업", "산업", "기업", "영업", "공업"})
_PARTICLE_RE = re.compile(
    r"(?:에서|으로|에게|로서|로써|을|를|은|는|이|가|로|와|과|의|도|만|란)$"
)

_NAME = r"[가-힣A-Za-z]+(?:\([가-힣A-Za-z·\s]{1,20}\))?"

_CODE_FIRST_RE = re.compile(
    r"(?<![\d.\-,])(\d{4})\s*[(\[{]?\s*(" + _NAME + r")\s*[)\]}]?"
)
_NAME_FIRST_RE = re.compile(
    r"(" + _NAME + r")\s*[(\[{]\s*(\d{4})\s*[)\]}]?"
)
_BARE_CODE_RE = re.compile(r"(?<![\d.\-])(\d{4})(?![\d.\-])")
_CONTEXT_WORDS = ("업종", "면허", "자격")


def _normalize_industry_name(name: str) -> str | None:
    """Return a clean industry name, or None if it is not one."""
    name = name.strip()
    base, paren = name, ""
    match = re.match(r"^(.+?)(\([가-힣A-Za-z·\s]{1,20}\))$", name)
    if match:
        base, paren = match.group(1).strip(), match.group(2)
    base = _PARTICLE_RE.sub("", base).strip()
    if len(base) < 2 or len(base) > 24:
        return None
    if base in _GENERIC_NAMES:
        return None
    if base.endswith(_STOP_ENDINGS):
        return None
    if not base.endswith(_INDUSTRY_SUFFIXES):
        return None
    return base + paren


def extract_licenses(text: str) -> list[RequiredLicense]:
    """Extract 4-digit KONEPS industry codes and their names.

    Recognized layouts::

        1468 소프트웨어사업자
        1468(소프트웨어사업자)
        소프트웨어사업자(1468)
        업종코드 : 0036, 0037        (codes without names)
    """
    found: dict[str, tuple[int, str | None]] = {}

    for match in _CODE_FIRST_RE.finditer(text):
        name = _normalize_industry_name(match.group(2))
        if name is None:
            continue
        _remember(found, match.group(1), name, match.start(1))

    for match in _NAME_FIRST_RE.finditer(text):
        name = _normalize_industry_name(match.group(1))
        if name is None:
            continue
        _remember(found, match.group(2), name, match.start(1))

    for line in text.split("\n"):
        if not any(word in line for word in _CONTEXT_WORDS):
            continue
        for match in _BARE_CODE_RE.finditer(line):
            code = match.group(1)
            if code not in found:
                found[code] = (match.start(1), None)

    ordered = sorted(found.items(), key=lambda item: item[1][0])
    return [RequiredLicense(code=code, name=name) for code, (_pos, name) in ordered]


def _remember(
    found: dict[str, tuple[int, str | None]],
    code: str,
    name: str | None,
    position: int,
) -> None:
    if code in found:
        first_pos, first_name = found[code]
        if first_name is None and name is not None:
            found[code] = (first_pos, name)
        return
    found[code] = (position, name)
