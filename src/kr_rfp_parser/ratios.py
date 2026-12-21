"""Technical / price evaluation ratio extraction."""

from __future__ import annotations

import re
from dataclasses import dataclass

from .models import EvalRatio

_RATIO_RE = re.compile(
    r"기술\s*(?:평가)?\s*(?:비율)?\s*[:：]?\s*가격\s*(?:평가)?\s*(?:비율)?\s*"
    r"(?:[:：=]|비율)?\s*(\d+(?:\.\d+)?)\s*[:：]\s*(\d+(?:\.\d+)?)"
)
_RATIO_SWAPPED_RE = re.compile(
    r"가격\s*(?:평가)?\s*(?:비율)?\s*[:：]?\s*기술\s*(?:평가)?\s*(?:비율)?\s*"
    r"(?:[:：=]|비율)?\s*(\d+(?:\.\d+)?)\s*[:：]\s*(\d+(?:\.\d+)?)"
)
_PERCENT_TECH_RE = re.compile(
    r"기술\s*(?:평가)?\s*(?:비율)?\s*(?:\(%\))?\s*[:：]?\s*(\d+(?:\.\d+)?)\s*%"
)
_PERCENT_PRICE_RE = re.compile(
    r"가격\s*(?:평가)?\s*(?:비율)?\s*(?:\(%\))?\s*[:：]?\s*(\d+(?:\.\d+)?)\s*%"
)
_POINT_TECH_RE = re.compile(
    r"기술\s*(?:평가)?\s*(?:점수|배점|평가)?\s*[:：]?\s*(\d+(?:\.\d+)?)\s*점"
)
_POINT_PRICE_RE = re.compile(
    r"가격\s*(?:평가)?\s*(?:점수|배점|평가)?\s*[:：]?\s*(\d+(?:\.\d+)?)\s*점"
)
_NUMBER_RE = re.compile(r"(\d+(?:\.\d+)?)")


@dataclass(frozen=True)
class LabeledRatio:
    """A ratio side given as its own labelled line."""

    value: str
    label: str


@dataclass(frozen=True)
class RatioResult:
    ratio: EvalRatio | None
    scaled: bool = False
    raw_sum: float | None = None


def _clean_number(value: float) -> float | int:
    rounded = round(value, 2)
    if rounded == int(rounded):
        return int(rounded)
    return rounded


def _parse_ratio_pair(
    tech_raw: float, price_raw: float
) -> tuple[float, float, bool, float]:
    total = tech_raw + price_raw
    if abs(total - 100) <= 0.01:
        return tech_raw, price_raw, False, total
    if abs(total - 10) <= 0.001:
        return tech_raw * 10, price_raw * 10, False, total
    return tech_raw / total * 100, price_raw / total * 100, True, total


def _kind_from_label(value: str, label: str) -> str:
    if "%" in value:
        return "percent"
    if "점" in value:
        return "points"
    if "점수" in label or "배점" in label:
        return "points"
    return "percent"


def _number_from_label_value(value: str) -> float | None:
    match = _NUMBER_RE.search(value)
    if match is None:
        return None
    return float(match.group(1))


def parse_eval_ratio(
    text: str,
    tech_labeled: LabeledRatio | None = None,
    price_labeled: LabeledRatio | None = None,
) -> RatioResult:
    """Extract the technical/price evaluation ratio.

    Recognition order:
      1. ratio form ("기술:가격 = 7:3", "기술평가:가격평가 = 80:20")
      2. labelled values on separate lines ("기술평가 비율 : 80%")
      3. percent form ("기술 80%, 가격 20%")
      4. point form ("기술평가 90점, 가격평가 10점")

    A ratio whose parts sum to 10 or 100 is read directly; any other sum is
    normalized to 100 and reported with ``scaled=True``.
    """
    match = _RATIO_RE.search(text)
    if match is not None:
        tech_raw = float(match.group(1))
        price_raw = float(match.group(2))
        return _from_pair(tech_raw, price_raw, swapped=False)

    match = _RATIO_SWAPPED_RE.search(text)
    if match is not None:
        price_raw = float(match.group(1))
        tech_raw = float(match.group(2))
        return _from_pair(tech_raw, price_raw, swapped=False)

    tech_value: float | None = None
    price_value: float | None = None

    if tech_labeled is not None:
        parsed = _number_from_label_value(tech_labeled.value)
        if parsed is not None:
            tech_value = parsed
    if price_labeled is not None:
        parsed = _number_from_label_value(price_labeled.value)
        if parsed is not None:
            price_value = parsed

    if tech_value is None:
        match = _PERCENT_TECH_RE.search(text) or _POINT_TECH_RE.search(text)
        if match is not None:
            tech_value = float(match.group(1))
    if price_value is None:
        match = _PERCENT_PRICE_RE.search(text) or _POINT_PRICE_RE.search(text)
        if match is not None:
            price_value = float(match.group(1))

    if tech_value is None and price_value is None:
        return RatioResult(ratio=None)

    if tech_value is not None and price_value is None and tech_value == 100:
        price_value = 0.0
    if price_value is not None and tech_value is None and price_value == 100:
        tech_value = 0.0

    ratio = EvalRatio(
        tech_percent=_clean_number(tech_value) if tech_value is not None else None,
        price_percent=_clean_number(price_value) if price_value is not None else None,
    )
    return RatioResult(ratio=ratio)


def _from_pair(tech_raw: float, price_raw: float, *, swapped: bool = False) -> RatioResult:
    if tech_raw < 0 or price_raw < 0 or (tech_raw + price_raw) <= 0:
        return RatioResult(ratio=None)
    tech, price, scaled, total = _parse_ratio_pair(tech_raw, price_raw)
    return RatioResult(
        ratio=EvalRatio(
            tech_percent=_clean_number(tech),
            price_percent=_clean_number(price),
        ),
        scaled=scaled,
        raw_sum=total if scaled else None,
    )
