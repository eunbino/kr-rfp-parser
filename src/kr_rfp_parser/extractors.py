"""Label extraction for Korean bid notice lines."""

from __future__ import annotations

import re
from dataclasses import dataclass

from .text import strip_bullet

# alias -> (canonical field, colon required when written on one line)
ALIASES: dict[str, tuple[str, bool]] = {
    "입찰공고번호": ("notice_id", False),
    "공고 번호": ("notice_id", False),
    "공고번호": ("notice_id", False),
    "건의 공고번호": ("notice_id", False),
    "입찰공고명": ("title", False),
    "공고명": ("title", False),
    "입찰건명": ("title", False),
    "사업명": ("title", False),
    "사업명칭": ("title", False),
    "용역명": ("title", False),
    "용역사업명": ("title", False),
    "건명": ("title", False),
    "발주기관": ("agency", False),
    "공고기관": ("agency", False),
    "입찰공고기관": ("agency", False),
    "계약기관": ("agency", False),
    "발주처": ("agency", False),
    "수요기관": ("demand_agency", False),
    "사용기관": ("demand_agency", False),
    "수요처": ("demand_agency", False),
    "추정가격(원)": ("estimated_price", False),
    "추정가격": ("estimated_price", False),
    "추정금액": ("estimated_price", False),
    "추정예산": ("estimated_price", False),
    "기초금액(원)": ("base_amount", False),
    "기초금액": ("base_amount", False),
    "예산금액": ("base_amount", False),
    "사업금액": ("base_amount", False),
    "총사업비": ("base_amount", False),
    "총예산": ("base_amount", False),
    "금액(부가가치세 포함)": ("base_amount", False),
    "전자입찰서 제출 마감일시": ("deadline", False),
    "입찰서 제출 마감일시": ("deadline", False),
    "입찰마감일시": ("deadline", False),
    "투찰마감일시": ("deadline", False),
    "제출마감일시": ("deadline", False),
    "전자입찰서 제출기한": ("deadline", False),
    "입찰서 제출기한": ("deadline", False),
    "제출기한": ("deadline", False),
    "입찰마감": ("deadline", False),
    "마감일시": ("deadline", False),
    "기술평가 비율(%)": ("tech_ratio", False),
    "기술평가 비율": ("tech_ratio", False),
    "기술평가비율": ("tech_ratio", False),
    "기술평가 점수": ("tech_ratio", False),
    "기술평가점수": ("tech_ratio", False),
    "기술점수": ("tech_ratio", False),
    "기술평가": ("tech_ratio", True),
    "가격평가 비율(%)": ("price_ratio", False),
    "가격평가 비율": ("price_ratio", False),
    "가격평가비율": ("price_ratio", False),
    "가격평가 점수": ("price_ratio", False),
    "가격평가점수": ("price_ratio", False),
    "가격점수": ("price_ratio", False),
    "가격평가": ("price_ratio", True),
}

_SORTED_ALIASES = sorted(ALIASES.items(), key=lambda item: len(item[0]), reverse=True)
_UNIT_SUFFIX_RE = re.compile(r"^\((?:원|%|점|비율)\)\s*")
_HEADING_RE = re.compile(r"^\s*(?:\[\d+\]|\d{1,2}[.)]\s+|[Ⅰ-Ⅹ])")

_NOTICE_ID_ALPHA_RE = re.compile(
    r"(?<![A-Za-z0-9])[A-Z]\d{2}[A-Z]{2}\d{8}(?:-\d{1,3})?(?![A-Za-z0-9])",
    re.IGNORECASE,
)
_NOTICE_ID_NUMERIC_RE = re.compile(r"(?<!\d)\d{11}(?:-\d{1,3})?(?!\d)")


@dataclass(frozen=True)
class LabeledValue:
    field: str
    raw_label: str
    value: str
    line_no: int


def _prepare_line(raw: str) -> str:
    line = strip_bullet(raw)
    return re.sub(r"[ \t]+", " ", line).strip()


def _match_alias_line(line: str) -> tuple[str, str, str | None, bool] | None:
    """Return (alias, field, inline value or None, colon_form)."""
    for alias, (field, require_colon) in _SORTED_ALIASES:
        if not line.startswith(alias):
            continue
        rest = line[len(alias) :]
        if rest and not (rest[0].isspace() or rest[0] == ":"):
            continue
        stripped = rest.strip()
        unit = _UNIT_SUFFIX_RE.match(stripped)
        if unit:
            stripped = stripped[unit.end() :].strip()
        if stripped.startswith(":"):
            value = stripped[1:].strip()
            return alias, field, value or None, True
        if stripped == "":
            return alias, field, None, True
        if not require_colon:
            return alias, field, stripped, False
    return None


def _next_line_value(raw_lines: list[str], index: int, prepared: list[str]) -> str | None:
    for j in range(index + 1, len(raw_lines)):
        cand = prepared[j]
        if not cand:
            continue
        if _HEADING_RE.match(raw_lines[j]):
            return None
        if _match_alias_line(cand) is not None:
            return None
        return cand
    return None


def extract_labeled_fields(text: str) -> list[LabeledValue]:
    """Collect label/value pairs in document order.

    Supports ``label : value``, ``label value`` for strong labels and
    label-only lines whose value sits on the next non-empty line.
    """
    raw_lines = text.split("\n")
    prepared = [_prepare_line(line) for line in raw_lines]
    found: list[LabeledValue] = []
    for index, line in enumerate(prepared):
        if not line:
            continue
        matched = _match_alias_line(line)
        if matched is None:
            continue
        alias, field, value, _colon_form = matched
        if value is None:
            value = _next_line_value(raw_lines, index, prepared)
        if value is None:
            continue
        found.append(
            LabeledValue(
                field=field,
                raw_label=alias,
                value=value.strip(),
                line_no=index + 1,
            )
        )
    return found


def first_by_field(values: list[LabeledValue]) -> dict[str, LabeledValue]:
    result: dict[str, LabeledValue] = {}
    for item in values:
        result.setdefault(item.field, item)
    return result


def find_notice_id(text: str) -> str | None:
    match = _NOTICE_ID_ALPHA_RE.search(text)
    if match is not None:
        return match.group(0).upper()
    match = _NOTICE_ID_NUMERIC_RE.search(text)
    if match is not None:
        return match.group(0)
    return None


def notice_id_from_label(value: str) -> str | None:
    found = find_notice_id(value)
    if found is not None:
        return found
    token = value.strip().split()[0] if value.strip() else ""
    token = token.strip("()[]{}.,;")
    if re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{5,19}", token) and any(
        ch.isdigit() for ch in token
    ):
        return token.upper()
    return None
