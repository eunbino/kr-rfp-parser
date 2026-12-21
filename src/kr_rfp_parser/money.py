"""KRW amount parsing and the estimated-price / base-amount conversion."""

from __future__ import annotations

import re
from decimal import Decimal, ROUND_HALF_UP

from .text import strip_parentheticals

_UNITS: dict[str | None, int] = {
    "억": 10**8,
    "천만": 10**7,
    "백만": 10**6,
    "만": 10**4,
    "천": 10**3,
    None: 1,
}

_TOKEN_RE = re.compile(r"(\d[\d,]*(?:\.\d+)?)\s*(억|천만|백만|만|천)?")


class AmountParseError(ValueError):
    """Raised when a money string cannot be read deterministically."""


def round_won(value: Decimal) -> int:
    """Round to whole won, half up (0.5 becomes 1)."""
    return int(value.quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def base_amount_from_estimate(estimate_krw: int) -> int:
    """기초금액 = 추정가격 + 부가가치세 10% (원 단위 반올림)."""
    return round_won(Decimal(estimate_krw) * Decimal("1.1"))


def estimate_from_base_amount(base_amount_krw: int) -> int:
    """추정가격 = 기초금액 / 1.1 (원 단위 반올림)."""
    return round_won(Decimal(base_amount_krw) / Decimal("1.1"))


def parse_krw_amount(value: str) -> int:
    """Parse a KRW amount written in Korean notice style.

    Supported forms::

        180,000,000원
        금 198,000,000 원 (부가가치세 포함)
        1억 8천만원
        1억 3,200만 원
        2천5백만원   -> 25,000,000 (compound 천 + 백만)

    Parenthetical notes are ignored. Korean word numerals (일금 오억원정)
    and units below 천 (백, 십) are not supported.
    """
    if not isinstance(value, str) or not value.strip():
        raise AmountParseError("빈 금액 문자열입니다")
    cleaned = strip_parentheticals(value)
    if "-" in cleaned or "−" in cleaned:
        raise AmountParseError(f"음수 금액은 지원하지 않습니다: {value!r}")
    tokens = [
        (match.group(1), match.group(2), match.start(), match.end())
        for match in _TOKEN_RE.finditer(cleaned)
    ]
    if not tokens:
        raise AmountParseError(f"숫자를 찾지 못했습니다: {value!r}")

    total = Decimal(0)
    for index, (number, unit, _start, _end) in enumerate(tokens):
        quantity = Decimal(number.replace(",", ""))
        if unit == "천" and _is_compound_thousand(tokens, index):
            multiplier = _UNITS["천만"]
        else:
            multiplier = _UNITS[unit]
        total += quantity * multiplier

    if total != total.to_integral_value():
        raise AmountParseError(f"원 단위 미만의 금액입니다: {value!r}")
    if total <= 0:
        raise AmountParseError(f"금액은 0보다 커야 합니다: {value!r}")
    return int(total)


def _is_compound_thousand(
    tokens: list[tuple[str, str | None, int, int]], index: int
) -> bool:
    """Treat 천 as 천만 in compact forms such as 2천5백만 (25,000,000)."""
    for _number, unit, _start, _end in tokens[index + 1 :]:
        if unit == "백만":
            return True
        if unit is not None:
            return False
    return False
