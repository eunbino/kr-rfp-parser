"""Naive regex baseline used only for the benchmark comparison.

This is the kind of extractor you write in ten minutes: one label regex per
field, assuming the label and value sit on the same line, plain ASCII colons,
digit-only won amounts and ``YYYY.MM.DD HH:MM``-style deadlines. It exists to
give the benchmark in ``run_benchmark.py`` a fixed point of comparison, not as
an alternative implementation.
"""

from __future__ import annotations

import re

FIELDS = (
    "notice_id",
    "title",
    "agency",
    "demand_agency",
    "estimated_price_krw",
    "base_amount_krw",
    "tech_percent",
    "price_percent",
    "license_codes",
    "joint_supply",
    "subcontracting",
    "deadline",
)


def _same_line(text: str, labels: str) -> str | None:
    match = re.search(rf"^[ \t]*(?:{labels})[ \t]*:[ \t]*(.+?)[ \t]*$", text, re.M)
    return match.group(1) if match else None


def _rule_line(text: str, keywords: str) -> str:
    for line in text.splitlines():
        if re.search(keywords, line):
            if any(word in line for word in ("불허", "금지", "불가")):
                return "not_allowed"
            if "허용" in line or "가능" in line:
                return "allowed"
            if "제한" in line:
                return "restricted"
            return "unspecified"
    return "unspecified"


def naive_extract(text: str) -> dict:
    out: dict = dict.fromkeys(FIELDS)

    match = re.search(r"[A-Z0-9]{4,}-[0-9]{2}", text)
    out["notice_id"] = match.group(0) if match else None

    out["title"] = _same_line(text, "공고명") or _same_line(text, "사업명")
    out["agency"] = _same_line(text, "발주기관|공고기관")
    out["demand_agency"] = _same_line(text, "수요기관")

    match = re.search(r"^[ \t]*추정가격[ \t]*:[ \t]*([0-9,]+)[ \t]*원", text, re.M)
    if match:
        out["estimated_price_krw"] = int(match.group(1).replace(",", ""))
    match = re.search(r"^[ \t]*기초금액[ \t]*:[ \t]*([0-9,]+)[ \t]*원", text, re.M)
    if match:
        out["base_amount_krw"] = int(match.group(1).replace(",", ""))

    match = re.search(r"기술평가\s*비율\s*:\s*(\d+)\s*%", text)
    if match:
        out["tech_percent"] = int(match.group(1))
    match = re.search(r"가격평가\s*비율\s*:\s*(\d+)\s*%", text)
    if match:
        out["price_percent"] = int(match.group(1))

    out["license_codes"] = re.findall(r"(?<!\d)(\d{4})(?!\d)", text)

    out["joint_supply"] = _rule_line(text, r"공동수급|컨소시엄")
    out["subcontracting"] = _rule_line(text, r"하도급")

    match = re.search(
        r"(\d{4})[.\-/]\s*(\d{1,2})[.\-/]\s*(\d{1,2})\.?.*?(\d{1,2}):(\d{2})",
        text,
    )
    if match:
        year, month, day, hour, minute = (int(part) for part in match.groups())
        out["deadline"] = (
            f"{year:04d}-{month:02d}-{day:02d}T{hour:02d}:{minute:02d}:00"
        )
    return out
