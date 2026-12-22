"""Top-level parsing and validation for bid notice text."""

from __future__ import annotations

import re
from typing import Any

from .dates import ParsedDeadline, parse_deadline
from .extractors import (
    LabeledValue,
    extract_labeled_fields,
    find_notice_id,
    first_by_field,
    notice_id_from_label,
)
from .critical import REVIEW_ISSUE_CODES, build_critical_checks
from .licenses import LicenseHit, extract_license_hits
from .money import (
    AmountParseError,
    base_amount_from_estimate,
    estimate_from_base_amount,
    parse_krw_amount,
)
from .ratios import LabeledRatio, parse_eval_ratio
from .models import ParseIssue, RequiredLicense, RfpNotice
from .rules import RuleParse, parse_joint_supply, parse_subcontracting
from .text import normalize_text

_STRONG_DEADLINE_WORDS = (
    "입찰마감",
    "투찰마감",
    "제출 마감",
    "제출마감",
    "전자입찰서",
    "입찰서 제출",
)
_WEAK_DEADLINE_WORDS = ("마감일시", "제출기한", "마감")


def parse_notice_dict(text: str) -> dict[str, Any]:
    """Parse text and return the JSON-ready dictionary."""
    return parse_notice(text).to_dict()


def parse_notice(text: str) -> RfpNotice:
    """Parse one bid notice text into an :class:`RfpNotice`.

    The parser is purely rule-based: it never calls a model and returns the
    same output for the same input.
    """
    normalized = normalize_text(text)
    labeled = extract_labeled_fields(normalized)
    first = first_by_field(labeled)
    notice = RfpNotice()
    issues: list[ParseIssue] = []

    _parse_identity(first, normalized, notice, issues)
    _parse_money(first, notice, issues)
    _parse_deadline(first, normalized, notice, issues)
    _parse_ratio(first, normalized, notice, issues)
    license_hits = _parse_licenses(normalized, notice, issues)
    joint = _parse_rules(normalized, notice, issues)
    _parse_critical(normalized, license_hits, joint, notice, issues)

    notice.issues = issues
    return notice


def _parse_identity(
    first: dict[str, LabeledValue],
    normalized: str,
    notice: RfpNotice,
    issues: list[ParseIssue],
) -> None:
    if "notice_id" in first:
        notice_id = notice_id_from_label(first["notice_id"].value)
        if notice_id is not None:
            notice.notice_id = notice_id
        else:
            issues.append(
                ParseIssue(
                    level="error",
                    code="INVALID_NOTICE_ID",
                    field="notice_id",
                    message=f"Could not parse notice number: {first['notice_id'].value!r}",
                )
            )
    else:
        notice_id = find_notice_id(normalized)
        if notice_id is not None:
            notice.notice_id = notice_id
        else:
            issues.append(
                ParseIssue(
                    level="error",
                    code="MISSING_NOTICE_ID",
                    field="notice_id",
                    message="Notice number not found",
                )
            )

    if "title" in first:
        title = first["title"].value.strip().strip("\"'").strip()
        if title:
            notice.title = title
    if notice.title is None:
        issues.append(
            ParseIssue(
                level="error",
                code="MISSING_TITLE",
                field="title",
                message="Title not found",
            )
        )

    if "agency" in first:
        notice.agency = first["agency"].value.strip() or None
    if "demand_agency" in first:
        notice.demand_agency = first["demand_agency"].value.strip() or None
    if notice.agency is None:
        issues.append(
            ParseIssue(
                level="warning",
                code="MISSING_AGENCY",
                field="agency",
                message="Issuing agency not found",
            )
        )


def _parse_money(
    first: dict[str, LabeledValue],
    notice: RfpNotice,
    issues: list[ParseIssue],
) -> None:
    for field, attr, attr_name in (
        ("estimated_price", "estimated_price_krw", "estimated_price_krw"),
        ("base_amount", "base_amount_krw", "base_amount_krw"),
    ):
        item = first.get(field)
        if item is None:
            continue
        try:
            amount = parse_krw_amount(item.value)
        except AmountParseError as exc:
            issues.append(
                ParseIssue(
                    level="error",
                    code="INVALID_AMOUNT",
                    field=attr_name,
                    message=str(exc),
                )
            )
            continue
        setattr(notice, attr, amount)

    estimate = notice.estimated_price_krw
    base = notice.base_amount_krw
    if estimate is None and base is None:
        if "estimated_price" not in first and "base_amount" not in first:
            issues.append(
                ParseIssue(
                    level="error",
                    code="MISSING_PRICE",
                    field="estimated_price_krw",
                    message="Neither estimated price nor base amount found",
                )
            )
        return
    if estimate is not None and base is None:
        notice.base_amount_krw = base_amount_from_estimate(estimate)
        notice.derived_fields.append("base_amount_krw")
    elif base is not None and estimate is None:
        notice.estimated_price_krw = estimate_from_base_amount(base)
        notice.derived_fields.append("estimated_price_krw")
    elif estimate is not None and base is not None:
        expected = base_amount_from_estimate(estimate)
        if abs(base - expected) > 1:
            issues.append(
                ParseIssue(
                    level="warning",
                    code="MONEY_INCONSISTENT",
                    field="base_amount_krw",
                    message=(
                        f"Estimated price {estimate:,} KRW x 1.1 is {expected:,} KRW, "
                        f"but the base amount is stated as {base:,} KRW"
                    ),
                )
            )


def _parse_deadline(
    first: dict[str, LabeledValue],
    normalized: str,
    notice: RfpNotice,
    issues: list[ParseIssue],
) -> None:
    deadline_raw: str | None = None
    parsed: ParsedDeadline | None = None

    if "deadline" in first:
        deadline_raw = first["deadline"].value
        parsed = parse_deadline(deadline_raw)

    if parsed is None:
        scanned = _scan_deadline_lines(normalized)
        if scanned is not None:
            line_text, parsed = scanned
            if deadline_raw is None:
                deadline_raw = line_text

    if parsed is None:
        if "deadline" in first:
            issues.append(
                ParseIssue(
                    level="error",
                    code="INVALID_DEADLINE",
                    field="deadline",
                    message=f"Could not parse deadline: {deadline_raw!r}",
                )
            )
        else:
            issues.append(
                ParseIssue(
                    level="error",
                    code="MISSING_DEADLINE",
                    field="deadline",
                    message="Bid submission deadline not found",
                )
            )
        return

    notice.deadline = parsed.to_iso()
    notice.deadline_raw = (deadline_raw or parsed.raw).strip()
    if not parsed.has_time:
        issues.append(
            ParseIssue(
                level="warning",
                code="DEADLINE_TIME_MISSING",
                field="deadline",
                message="Deadline has no time of day",
            )
        )
    if parsed.weekday_matches is False:
        from .dates import WEEKDAY_CHARS

        actual = WEEKDAY_CHARS[parsed.value.weekday()]
        issues.append(
            ParseIssue(
                level="warning",
                code="WEEKDAY_MISMATCH",
                field="deadline",
                message=(
                    f"Stated weekday ({parsed.annotated_weekday}) does not match "
                    f"the actual weekday ({actual})"
                ),
            )
        )


def _scan_deadline_lines(
    normalized: str,
) -> tuple[str, ParsedDeadline] | None:
    candidates: list[tuple[int, str, ParsedDeadline]] = []
    for raw_line in normalized.split("\n"):
        line = re.sub(r"\s+", " ", raw_line).strip()
        if not line:
            continue
        if "공고마감" in line or "게시" in line:
            continue
        is_strong = any(word in line for word in _STRONG_DEADLINE_WORDS)
        is_weak = any(word in line for word in _WEAK_DEADLINE_WORDS)
        if not (is_strong or is_weak):
            continue
        parsed = parse_deadline(line)
        if parsed is not None:
            candidates.append((0 if is_strong else 1, line, parsed))
    if not candidates:
        return None
    candidates.sort(key=lambda item: item[0])
    _rank, line, parsed = candidates[0]
    return line, parsed


def _labeled_ratio(item: LabeledValue | None) -> LabeledRatio | None:
    if item is None:
        return None
    return LabeledRatio(value=item.value, label=item.raw_label)


def _parse_ratio(
    first: dict[str, LabeledValue],
    normalized: str,
    notice: RfpNotice,
    issues: list[ParseIssue],
) -> None:
    result = parse_eval_ratio(
        normalized,
        tech_labeled=_labeled_ratio(first.get("tech_ratio")),
        price_labeled=_labeled_ratio(first.get("price_ratio")),
    )
    if result.ratio is not None:
        notice.eval_ratio = result.ratio
    if result.scaled:
        issues.append(
            ParseIssue(
                level="warning",
                code="EVAL_RATIO_SCALED",
                field="eval_ratio",
                message=(
                    f"Technical:price ratio sums to {result.raw_sum:g}; "
                    "rescaled to 100"
                ),
            )
        )

    tech = notice.eval_ratio.tech_percent
    price = notice.eval_ratio.price_percent
    if tech is None and price is None:
        issues.append(
            ParseIssue(
                level="warning",
                code="MISSING_EVAL_RATIO",
                field="eval_ratio",
                message="Evaluation ratio not found",
            )
        )
    elif tech is None or price is None:
        issues.append(
            ParseIssue(
                level="warning",
                code="EVAL_RATIO_INCOMPLETE",
                field="eval_ratio",
                message="Only one of technical/price ratio found",
            )
        )
    elif abs(tech + price - 100) > 0.01:
        issues.append(
            ParseIssue(
                level="warning",
                code="EVAL_RATIO_SUM",
                field="eval_ratio",
                message=f"Technical + price ratios sum to {tech + price:g}% (not 100%)",
            )
        )


def _parse_licenses(
    normalized: str,
    notice: RfpNotice,
    issues: list[ParseIssue],
) -> list[LicenseHit]:
    hits = extract_license_hits(normalized)
    notice.required_licenses = [
        RequiredLicense(code=hit.code, name=hit.name) for hit in hits
    ]
    if not notice.required_licenses:
        issues.append(
            ParseIssue(
                level="warning",
                code="MISSING_LICENSES",
                field="required_licenses",
                message="No 4-digit licence code (industry requirement) found",
            )
        )
    return hits


def _parse_rules(
    normalized: str,
    notice: RfpNotice,
    issues: list[ParseIssue],
) -> RuleParse:
    joint = parse_joint_supply(normalized)
    for field, parsed in (
        ("joint_supply", joint),
        ("subcontracting", parse_subcontracting(normalized)),
    ):
        setattr(notice, field, parsed.result)
        if parsed.result.status == "unspecified":
            issues.append(
                ParseIssue(
                    level="warning",
                    code="RULE_UNSPECIFIED",
                    field=field,
                    message="Could not classify joint-supply/subcontracting from any sentence",
                )
            )
        elif parsed.conflicts:
            issues.append(
                ParseIssue(
                    level="warning",
                    code="RULE_CONFLICT",
                    field=field,
                    message="Conflicting sentences found: "
                    + " | ".join(parsed.conflicts),
                )
            )
    return joint


def _parse_critical(
    normalized: str,
    license_hits: list[LicenseHit],
    joint: RuleParse,
    notice: RfpNotice,
    issues: list[ParseIssue],
) -> None:
    """Attach confidence-guarded checks for the four disqualification items."""
    checks = build_critical_checks(
        normalized,
        license_hits=license_hits,
        joint_supply=joint,
        eval_ratio=notice.eval_ratio,
    )
    notice.critical_checks = checks
    for check in checks:
        if not check.needs_review:
            continue
        source = check.source or {}
        where_parts: list[str] = []
        if source.get("page"):
            where_parts.append(f"p.{source['page']}")
        if source.get("section"):
            where_parts.append(str(source["section"]))
        if source.get("line"):
            where_parts.append(f"line {source['line']}")
        message = f"{check.label}: needs review (?) - {'; '.join(check.reasons)}"
        if where_parts:
            message += " | at " + " / ".join(where_parts)
        if source.get("snippet"):
            message += f" | {str(source['snippet'])[:80]}"
        issues.append(
            ParseIssue(
                level="warning",
                code=REVIEW_ISSUE_CODES[check.item],
                field=f"critical_checks.{check.item}",
                message=message,
            )
        )
