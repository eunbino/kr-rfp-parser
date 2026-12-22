"""KONEPS industry code extraction (licence requirements)."""

from __future__ import annotations

import re
from dataclasses import dataclass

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
# A bare 4-digit number only counts as an industry code when it is not part
# of a date such as "2026년" or "2026학년도".
_BARE_CODE_RE = re.compile(r"(?<![\d.\-])(\d{4})(?![\d.\-])(?!\s*(?:년|학|월|일))")
_LABELED_CODE_RE = re.compile(r"업종\s*코드\s*[:：]?\s*(\d{4})(?!\d)")
_NAME_TOKEN_RE = re.compile(r"[가-힣A-Za-z]+(?:\([가-힣A-Za-z·\s]{1,20}\))?")
# "소프트웨어 사업자(컴퓨터 관련 서비스사업, 1468)": code listed after a
# description inside the parentheses of an industry name.
_PAREN_LISTED_CODE_RE = re.compile(r"\(([^()]{1,50}?)[,\s]+(\d{4})\s*\)")
_CONTEXT_WORDS = ("업종", "면허")


@dataclass(frozen=True)
class LicenseHit:
    """One industry code occurrence with its position in the input text."""

    code: str
    name: str | None
    offset: int
    kind: str  # "code_first" | "name_first" | "bare"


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


def extract_license_hits(text: str) -> list[LicenseHit]:
    """Extract industry code occurrences, keeping offsets and match kind.

    Recognized layouts::

        1468 소프트웨어사업자
        1468(소프트웨어사업자)
        소프트웨어사업자(1468)
        업종코드 : 0036, 0037        (codes without names)
    """
    found: dict[str, tuple[int, str | None, str]] = {}

    for match in _CODE_FIRST_RE.finditer(text):
        name = _normalize_industry_name(match.group(2))
        if name is None:
            continue
        _remember(found, match.group(1), name, match.start(1), "code_first")

    for match in _NAME_FIRST_RE.finditer(text):
        name = _normalize_industry_name(match.group(1))
        if name is None:
            continue
        _remember(found, match.group(2), name, match.start(1), "name_first")

    line_start = 0
    for line in text.split("\n"):
        if any(word in line for word in _CONTEXT_WORDS):
            for match in _BARE_CODE_RE.finditer(line):
                code = match.group(1)
                _remember(
                    found,
                    code,
                    None,
                    line_start + match.start(1),
                    "bare",
                )
        line_start += len(line) + 1

    # "업종코드: 1468" where the name sits before/around the labelled code.
    last_end = 0
    for match in _LABELED_CODE_RE.finditer(text):
        code = match.group(1)
        name = _nearest_name(text, match.start(), floor=last_end)
        _remember(found, code, name, match.start(1), "labeled")
        last_end = match.end()

    # "소프트웨어 사업자(컴퓨터 관련 서비스사업, 1468)"
    for match in _PAREN_LISTED_CODE_RE.finditer(text):
        interior_raw = re.sub(r"업종\s*코드.*$", "", match.group(1))
        interior_raw = interior_raw.split(",")[0]
        interior = re.sub(r"\s+", "", interior_raw)
        code = match.group(2)
        if len(interior) < 2 or interior.endswith(_STOP_ENDINGS):
            continue
        prefix = text[max(0, match.start() - 60) : match.start()]
        base = _suffix_industry_name(prefix)
        if base is None and not interior.endswith(_INDUSTRY_SUFFIXES):
            continue
        name = f"{base}({interior})" if base and interior else (base or interior)
        _remember(found, code, name, match.start(2), "paren")

    ordered = sorted(found.items(), key=lambda item: item[1][0])
    return [
        LicenseHit(code=code, name=name, offset=pos, kind=kind)
        for code, (pos, name, kind) in ordered
    ]


def extract_licenses(text: str) -> list[RequiredLicense]:
    """Extract 4-digit KONEPS industry codes and their names."""
    return [
        RequiredLicense(code=hit.code, name=hit.name)
        for hit in extract_license_hits(text)
    ]


def _suffix_industry_name(prefix: str) -> str | None:
    """Return the shortest trailing word window that reads as an industry name."""
    words = re.findall(r"[가-힣A-Za-z]+", prefix)
    for size in range(1, 5):
        if len(words) < size:
            break
        if len(words[-size]) < 2:
            # A single-syllable fragment comes from a word split across lines.
            continue
        candidate = "".join(words[-size:])
        if candidate in ("사업자", "업체", "공사업"):
            continue
        name = _normalize_industry_name(candidate)
        if name:
            return name
    return None


def _nearest_name(text: str, pos: int, floor: int = 0) -> str | None:
    """Find the industry name closest before (or just after) a code label.

    Newlines inside the window are removed first so names split across lines
    ("소프트웨어사업자(컴퓨터관련\\n서비스사업)") still resolve.  Among valid
    candidates the longest one is taken, which avoids truncated fragments such
    as "서비스사업".  ``floor`` stops the backward window at the previous code
    label so a neighbouring code's name is not reused.
    """

    def best_in(chunk: str) -> str | None:
        candidates: list[tuple[int, int, int, str, str]] = []
        for match in _NAME_TOKEN_RE.finditer(chunk):
            raw = match.group(0)
            name = _normalize_industry_name(raw)
            if not name:
                continue
            tail = chunk[match.end() : match.end() + 40]
            combined = name
            if "(" not in name:
                paren = re.match(r"^\(([가-힣A-Za-z·\s]{2,20})(?:[,)]|\s)", tail)
                if paren and "업종" not in paren.group(1):
                    combined = f"{name}({paren.group(1).strip()})"
            candidates.append((len(combined), match.end(), match.start(), combined, name))
        if not candidates:
            return None
        candidates.sort(key=lambda item: (item[0], item[1]), reverse=True)
        return candidates[0][3]

    before = re.sub(r"\n", "", text[max(floor, pos - 120) : pos])
    # A 4-digit code inside the window belongs to a neighbouring requirement;
    # names before it are not ours (e.g. "…(업종코드: 1469)와 (…)(업종코드: 1468)").
    cut = 0
    for number in re.finditer(r"(?<!\d)\d{4}(?!\d)", before):
        cut = number.end()
    if cut:
        before = before[cut:]
    name = best_in(before)
    if name:
        return name
    after = re.sub(r"\n", "", text[pos : pos + 80])
    return best_in(after)


def _remember(
    found: dict[str, tuple[int, str | None, str]],
    code: str,
    name: str | None,
    position: int,
    kind: str,
) -> None:
    if code in found:
        first_pos, first_name, first_kind = found[code]
        if first_name is None and name is not None:
            found[code] = (first_pos, name, kind or first_kind)
        return
    found[code] = (position, name, kind)
