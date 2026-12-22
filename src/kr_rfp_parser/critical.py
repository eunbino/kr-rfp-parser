"""Confidence-guarded screening for disqualification-critical bid items.

Four items decide disqualification before any scoring: participation licence
codes (참가자격 업종코드), joint supply (공동수급 허용/제한), performance scope
(실적 인정 범위) and the evaluation criteria table (평가항목·배점표).

Real attachment bundles (HWP/HWPX/PDF converted to text) flatten tables and
mix documents (공고문 + 제안요청서), so a definite O/X can be wrong.  Each
check therefore returns one of:

* ``"O"`` — confirmed present / allowed,
* ``"X"`` — confirmed absent / not allowed,
* ``"?"`` — needs review: confidence is low (flattened table, conflicting
  sentences, fragment-only evidence).  A ``"?"`` verdict always carries at
  least one reason and the source location (line, page when the text uses
  form-feed page breaks, section heading and a short snippet).
"""

from __future__ import annotations

import re
from bisect import bisect_right
from typing import Any, Iterator

from .licenses import LicenseHit
from .models import CriticalCheck, EvalRatio
from .rules import RuleParse
from .text import collapse_ws, split_sentences_with_offsets

ITEM_LABELS = {
    "participation_license": "Participation licence code",
    "joint_supply": "Joint supply",
    "performance_scope": "Performance scope",
    "evaluation_table": "Evaluation criteria table",
}

REVIEW_ISSUE_CODES = {
    "participation_license": "REVIEW_PARTICIPATION_LICENSE",
    "joint_supply": "REVIEW_JOINT_SUPPLY",
    "performance_scope": "REVIEW_PERFORMANCE_SCOPE",
    "evaluation_table": "REVIEW_EVALUATION_TABLE",
}

_PAGE_NUMBER_LINE_RE = re.compile(r"^[-\s]*\d{1,3}[-\s]*$")
_PAGE_BREAK_RE = re.compile(r"\f")
_HEADING_RE = re.compile(
    r"^(?:"
    r"(?:[ⅠⅡⅢⅣⅤⅥⅦⅧⅨⅩ]+\.?|\d{1,2}[.)]|[가-하]\.|제\s*\d+\s*[장절])\s*\S"
    r"|【[^】]{1,40}】"
    r"|\[[^\]]{1,40}\]"
    r"|[□❍○◎◈■]\s*\S"
    r")"
)
_ROMAN_ONLY_RE = re.compile(r"^[ⅠⅡⅢⅣⅤⅥⅦⅧⅨⅩ]+\.?$")


def _compact(value: str) -> str:
    return re.sub(r"\s+", "", value)


class SourceIndex:
    """Map character offsets to line, page, section heading and snippet."""

    def __init__(self, text: str) -> None:
        self.text = text
        self.has_pages = "\f" in text
        self.lines: list[str] = text.split("\n")
        self.line_starts: list[int] = []
        offset = 0
        for line in self.lines:
            self.line_starts.append(offset)
            offset += len(line) + 1

    def iter_lines(self) -> Iterator[tuple[str, int]]:
        for line, start in zip(self.lines, self.line_starts):
            yield line, start

    def line_index(self, offset: int) -> int:
        index = bisect_right(self.line_starts, max(offset, 0)) - 1
        return max(index, 0)

    def page(self, offset: int) -> int | None:
        if not self.has_pages:
            return None
        # A line may start with the form-feed itself; counting through the
        # offset puts that line on the page it opens.
        return self.text.count("\f", 0, max(offset, 0) + 1) + 1

    def section(self, offset: int) -> str | None:
        index = self.line_index(offset)
        steps = 0
        while index >= 0 and steps < 120:
            line = self.lines[index].replace("\f", " ").strip()
            steps += 1
            index -= 1
            if not line or _PAGE_NUMBER_LINE_RE.match(line):
                continue
            if _ROMAN_ONLY_RE.match(line):
                following = self._next_non_empty(index + 1)
                if following:
                    return collapse_ws(f"{line} {following}")[:70]
                continue
            if _HEADING_RE.match(line) and len(line) <= 100:
                return collapse_ws(line)[:70]
        return None

    def _next_non_empty(self, index: int) -> str | None:
        steps = 0
        while index < len(self.lines) and steps < 4:
            line = self.lines[index].replace("\f", " ").strip()
            if line:
                return line
            index += 1
            steps += 1
        return None

    def snippet(self, offset: int, max_len: int = 160) -> str:
        index = self.line_index(offset)
        line = collapse_ws(self.lines[index].replace("\f", " "))
        if len(line) < 30 and index + 1 < len(self.lines):
            following = collapse_ws(self.lines[index + 1].replace("\f", " "))
            if following:
                line = f"{line} {following}".strip()
        return line[:max_len]

    def locate(self, offset: int) -> dict[str, Any]:
        return {
            "page": self.page(offset),
            "line": self.line_index(offset) + 1,
            "section": self.section(offset),
            "snippet": self.snippet(offset),
        }


def _first_keyword(text: str, words: tuple[str, ...]) -> int | None:
    best: int | None = None
    for word in words:
        pos = text.find(word)
        if pos != -1 and (best is None or pos < best):
            best = pos
    return best


def _check(
    item: str,
    verdict: str,
    summary: str,
    *,
    reasons: tuple[str, ...] = (),
    source: dict[str, Any] | None = None,
    details: dict[str, Any] | None = None,
) -> CriticalCheck:
    return CriticalCheck(
        item=item,
        label=ITEM_LABELS[item],
        verdict=verdict,
        summary=summary,
        reasons=reasons,
        source=source,
        details=details or {},
    )


# ---------------------------------------------------------------------------
# 1. Participation licence codes
# ---------------------------------------------------------------------------

_LICENSE_KEYWORDS = ("업종", "소프트웨어사업자", "업종코드")
_YEAR_LIKE_RE = re.compile(r"^(?:19|20)\d{2}$")
_ALTERNATIVE_RE = re.compile(r"또는|택\s*1|중\s*하나|하나만")
_NO_LICENSE_RE = re.compile(r"(?:업종|면허)[^\n]{0,20}(?:제한\s*없|제한은\s*없|무관)")


def _license_check(idx: SourceIndex, hits: list[LicenseHit]) -> CriticalCheck:
    confident = [hit for hit in hits if hit.name or hit.kind == "labeled"]
    bare = [hit for hit in hits if not hit.name and hit.kind == "bare"]
    suspicious_bare = [hit for hit in bare if not _YEAR_LIKE_RE.match(hit.code)]
    year_bare = [hit for hit in bare if _YEAR_LIKE_RE.match(hit.code)]

    if not hits:
        match = _NO_LICENSE_RE.search(idx.text)
        if match:
            return _check(
                "participation_license",
                "X",
                "No industry-code restriction stated",
                source=idx.locate(match.start()),
            )
        keyword = _first_keyword(idx.text, _LICENSE_KEYWORDS)
        if keyword is None:
            return _check(
                "participation_license",
                "X",
                "No participation licence code requirement mentioned",
            )
        return _check(
            "participation_license",
            "?",
            "Industry-code wording present but no 4-digit code confirmed",
            reasons=("no 4-digit licence code found",),
            source=idx.locate(keyword),
        )

    if confident:
        first = confident[0]
        window = idx.text[max(0, first.offset - 60) : first.offset + 160]
        alternatives = bool(_ALTERNATIVE_RE.search(window))
        reasons: list[str] = []
        if suspicious_bare:
            reasons.append("bare 4-digit code(s) without an industry name also found; check the table/context")
        codes = ", ".join(
            f"{hit.code} {collapse_ws(hit.name)}" if hit.name else f"{hit.code} (industry code)"
            for hit in confident
        )
        if len(codes) > 90:
            codes = codes[:89] + "…"
        summary = f"Required licence code: {codes}"
        if alternatives:
            summary += " (includes an 'or' alternative)"
        details = {
            "codes": [
                {"code": hit.code, "name": hit.name, "kind": hit.kind}
                for hit in confident
            ],
            "bare_codes": [hit.code for hit in suspicious_bare],
            "alternatives": alternatives,
        }
        if reasons:
            return _check(
                "participation_license",
                "?",
                summary,
                reasons=tuple(reasons),
                source=idx.locate(first.offset),
                details=details,
            )
        return _check(
            "participation_license",
            "O",
            summary,
            source=idx.locate(first.offset),
            details=details,
        )

    if suspicious_bare:
        first = suspicious_bare[0]
        return _check(
            "participation_license",
            "?",
            "Only bare 4-digit codes found (no industry name): "
            + ", ".join(hit.code for hit in suspicious_bare[:6]),
            reasons=("codes have no industry name; check the table/context",),
            source=idx.locate(first.offset),
            details={"bare_codes": [hit.code for hit in suspicious_bare]},
        )

    # Only year-like bare numbers were found (e.g. "2026학년도" on an 업종 line).
    keyword = _first_keyword(idx.text, _LICENSE_KEYWORDS) or year_bare[0].offset
    return _check(
        "participation_license",
        "?",
        "Industry wording present but no valid licence code confirmed",
        reasons=("only a year-like 4-digit number was found",),
        source=idx.locate(keyword),
    )


# ---------------------------------------------------------------------------
# 2. Joint supply (공동수급)
# ---------------------------------------------------------------------------

_STATUS_EN = {
    "allowed": "allowed",
    "not_allowed": "not allowed",
    "restricted": "restricted",
    "unspecified": "undecidable",
}
_JOINT_KEYWORDS = ("공동수급", "공동도급", "컨소시엄")
# Words showing that a negation/allowance applies to a mode or sub-condition,
# not to joint supply as a whole (e.g. "분담이행방식은 불허").
_JOINT_QUALIFIERS = (
    "분담이행",
    "공동이행방식은",
    "재하도급",
    "중복",
    "변경",
    "해지",
    "승인",
    "외부전문가",
    "협정서",
    "합의각서",
    "한정",
    "경우에한",
)


def _joint_check(idx: SourceIndex, parsed: RuleParse) -> CriticalCheck:
    result = parsed.result
    if result.status == "unspecified":
        keyword = _first_keyword(idx.text, _JOINT_KEYWORDS)
        return _check(
            "joint_supply",
            "?",
            "Joint supply not determined",
            reasons=("no sentence states whether joint supply is allowed",),
            source=idx.locate(keyword) if keyword is not None else None,
            details={"status": result.status},
        )

    first = parsed.decisions[0]
    reasons: list[str] = []
    if parsed.conflicts:
        reasons.append(f"conflicting decision sentences found ({len(parsed.conflicts)})")
    compact = _compact(first.sentence)
    if any(token in compact for token in _JOINT_QUALIFIERS):
        reasons.append("wording seems limited to a specific mode or condition, not joint supply as a whole")
    if result.status == "restricted":
        reasons.append("only '제한' (restriction) wording found; allowed scope needs review")
    if len(first.sentence) < 12:
        reasons.append("evidence sentence is very short; check context")

    if reasons:
        return _check(
            "joint_supply",
            "?",
            f"Joint supply held for review (first read: {_STATUS_EN[result.status]})",
            reasons=tuple(reasons),
            source=idx.locate(first.offset),
            details={
                "raw_status": result.status,
                "evidence": result.evidence,
                "conflicts": list(parsed.conflicts),
            },
        )

    verdict = "O" if result.status == "allowed" else "X"
    summary = "Joint supply allowed" if verdict == "O" else "Joint supply not allowed"
    return _check(
        "joint_supply",
        verdict,
        summary,
        source=idx.locate(first.offset),
        details={"status": result.status, "evidence": result.evidence},
    )


# ---------------------------------------------------------------------------
# 3. Performance scope (실적 인정 범위)
# ---------------------------------------------------------------------------

_PERF_YEARS_RE = re.compile(r"최근\s*(\d+)\s*년")
_PERF_AMOUNT_RE = re.compile(r"(\d+(?:\.\d+)?)\s*(억|천만|백만|만)\s*원")
_PERF_COUNT_RE = re.compile(r"(\d+)\s*건\s*이상")
_PERF_DOMAIN_RE = re.compile(
    r"유사\s*(?:사업|용역|분야)|동등\s*이상\s*사업|동일\s*분야|해당\s*분야"
    r"|구축\s*실적|납품\s*실적|수행\s*실적|수행실적|사업\s*실적|용역\s*실적"
)
_PERF_NONE_RE = re.compile(r"실적\s*제한\s*없|실적\s*요건\s*없|실적\s*없음")
# Boilerplate clauses about startup-company credit-rating scores, not 실적 범위.
_PERF_NOISE_TOKENS = ("창업기업", "사업을 개시", "신용평가")


def _in_table_fragment(idx: SourceIndex, offset: int) -> bool:
    """True when the line sits among table header fragments or bare numbers."""
    index = idx.line_index(offset)
    neighbours = 0
    numeric = 0
    for delta in (-2, -1, 1, 2):
        j = index + delta
        if j < 0 or j >= len(idx.lines):
            continue
        line = idx.lines[j].replace("\f", " ").strip()
        if not line:
            continue
        neighbours += 1
        if _NUMERIC_ONLY_RE.match(line) or _compact(line) in _TABLE_HEADER_TOKENS:
            numeric += 1
    return neighbours > 0 and numeric >= 2


def _looks_like_toc(sentence: str) -> bool:
    if re.search(r"(?:\.{2,}|·{2,}|…{2,})\s*\d{1,3}\s*$", sentence):
        return True
    if "목차" in sentence:
        return True
    # TOC entries such as "[붙임 3호 서식]수행실적총괄표 53".
    if re.match(r"^\s*[\[<]?붙임", sentence) and re.search(r"\d{1,3}\s*$", sentence):
        return True
    return False


def _performance_check(idx: SourceIndex) -> CriticalCheck:
    sentences = split_sentences_with_offsets(idx.text)
    perf_sentences = [
        (s, off)
        for s, off in sentences
        if "실적" in s and not _looks_like_toc(s)
    ]

    if not perf_sentences:
        match = _PERF_NONE_RE.search(idx.text)
        if match:
            return _check(
                "performance_scope",
                "X",
                "No performance restriction stated",
                source=idx.locate(match.start()),
            )
        return _check(
            "performance_scope",
            "X",
            "No performance requirement mentioned",
        )

    strong: list[dict[str, Any]] = []
    periods: set[int] = set()
    for sentence, offset in perf_sentences:
        context = idx.text[max(0, offset - 160) : offset + len(sentence) + 40]
        if any(token in sentence for token in _PERF_NOISE_TOKENS) or "창업" in context:
            continue
        years = [int(y) for y in _PERF_YEARS_RE.findall(sentence)]
        domain = bool(_PERF_DOMAIN_RE.search(sentence))
        amounts = [f"{a}{u}원" for a, u in _PERF_AMOUNT_RE.findall(sentence)]
        counts = [f"{c}건 이상" for c in _PERF_COUNT_RE.findall(sentence)]
        if "실적증명서" in sentence and not (years or domain or amounts or counts):
            continue
        if not (years or (domain and (amounts or counts)) or (domain and "인정" in sentence)):
            continue
        strong.append(
            {
                "sentence": sentence,
                "offset": offset,
                "years": years,
                "amounts": amounts,
                "counts": counts,
                "domain": domain,
                "score": (2 if years else 0) + (1 if domain else 0) + (1 if (amounts or counts) else 0),
            }
        )
        periods.update(years)

    strong.sort(key=lambda item: item["score"], reverse=True)

    if not strong:
        # Prefer a requirement-looking sentence over incidental mentions.
        requirement_words = ("입찰", "참가", "자격", "평가", "유사", "인정", "제출")
        fallback = max(
            perf_sentences,
            key=lambda item: sum(word in item[0] for word in requirement_words),
        )
        return _check(
            "performance_scope",
            "?",
            "Performance wording present but scope not confirmed",
            reasons=("no sentence combines period, amount and similarity criteria",),
            source=idx.locate(fallback[1]),
            details={"candidates": [s[:100] for s, _ in perf_sentences[:3]]},
        )

    if len(periods) > 1:
        first = strong[0]
        return _check(
            "performance_scope",
            "?",
            "Conflicting performance periods: "
            + ", ".join(f"last {year} years" for year in sorted(periods)),
            reasons=("performance period appears with multiple values in the document",),
            source=idx.locate(first["offset"]),
            details={
                "period_years": sorted(periods),
                "candidates": [item["sentence"][:100] for item in strong[:3]],
            },
        )

    if all(len(item["sentence"]) < 15 for item in strong) or all(
        _in_table_fragment(idx, item["offset"]) for item in strong
    ):
        first = strong[0]
        return _check(
            "performance_scope",
            "?",
            "Performance scope only found in table fragments",
            reasons=("only short fragment/table sentences state the scope; check row structure",),
            source=idx.locate(first["offset"]),
            details={"candidates": [item["sentence"][:100] for item in strong[:3]]},
        )

    first = strong[0]
    summary = collapse_ws(first["sentence"])
    if len(summary) > 100:
        summary = summary[:99] + "…"
    details = {
        "period_years": sorted(periods),
        "amounts": [a for item in strong for a in item["amounts"]][:5],
        "counts": [c for item in strong for c in item["counts"]][:5],
        "candidates": [item["sentence"][:100] for item in strong[:3]],
    }
    return _check(
        "performance_scope",
        "O",
        f"Performance scope: {summary}",
        source=idx.locate(first["offset"]),
        details=details,
    )


# ---------------------------------------------------------------------------
# 4. Evaluation criteria table (평가항목·배점표)
# ---------------------------------------------------------------------------

_TABLE_HEADER_TOKENS = frozenset(
    {
        "구분",
        "평가항목",
        "평가요소",
        "평가내용",
        "평가부문",
        "평가구분",
        "평가방법",
        "평가기준",
        "배점",
        "배점한도",
        "계",
        "합계",
        "총계",
        "총합",
        "비고",
        "점수",
        "정량평가",
        "정성평가",
    }
)
_NUMERIC_ONLY_RE = re.compile(r"^\d{1,3}(?:\.\d+)?\s*(?:점)?$")
_ROW_WITH_SCORE_RE = re.compile(r"^(.+?)\s+(\d{1,3}(?:\.\d+)?)\s*점\s*$")
_TOTAL_RE = re.compile(r"(?:합\s*계|총\s*계|총\s*합)\s*[:：]?\s*(\d{1,3}(?:\.\d+)?)")
_TOTAL_LINE_TOKENS = ("합계", "총계", "총합", "계")


def _number(value: float) -> float | int:
    return int(value) if float(value).is_integer() else value


def _table_window_stats(window: list[tuple[str, int]]) -> tuple[int, int, bool]:
    isolated = sum(1 for line, _ in window if _compact(line) in _TABLE_HEADER_TOKENS)
    numeric_count = sum(1 for line, _ in window if _NUMERIC_ONLY_RE.match(line.strip()))
    has_total = any(
        re.search(r"(?:합\s*계|총\s*계|총\s*합)", line) or _compact(line) in _TOTAL_LINE_TOKENS
        for line, _ in window
    )
    return isolated, numeric_count, has_total


def _find_table_anchor(lines: list[tuple[str, int]]) -> int | None:
    for index, (line, _offset) in enumerate(lines):
        compact = _compact(line)
        if "배점" not in compact:
            continue
        # A real header line is short; a sentence mentioning 배점 is not a table.
        candidate = len(compact) <= 24 and any(
            key in compact
            for key in ("평가항목", "평가요소", "평가내용", "평가부문", "평가구분")
        )
        # Isolated header tokens (flattened table): "배점" next to "평가항목".
        if not candidate and len(compact) <= 10:
            low = max(0, index - 3)
            high = min(len(lines), index + 4)
            for neighbour in range(low, high):
                if neighbour == index:
                    continue
                other = _compact(lines[neighbour][0])
                if other in (
                    "평가항목",
                    "평가요소",
                    "평가내용",
                    "평가부문",
                    "평가구분",
                    "평가항목·배점",
                    "평가항목및배점",
                ):
                    candidate = True
                    break
        if not candidate:
            continue
        # Accept only when the following block actually looks like a table.
        window = lines[index : min(len(lines), index + 70)]
        isolated, numeric_count, has_total = _table_window_stats(window)
        if isolated >= 2 or numeric_count >= 3 or (has_total and numeric_count >= 1):
            return index
    return None


def _evaluation_check(idx: SourceIndex, ratio: EvalRatio) -> CriticalCheck:
    lines = list(idx.iter_lines())
    anchor = _find_table_anchor(lines)
    ratio_complete = ratio.tech_percent is not None and ratio.price_percent is not None
    ratio_dict = ratio.to_dict()

    if anchor is None:
        if ratio_complete:
            keyword = _first_keyword(idx.text, ("기술평가", "기술:가격", "기술 : 가격", "평가"))
            return _check(
                "evaluation_table",
                "O",
                f"Evaluation weights confirmed (tech {ratio.tech_percent}% / price {ratio.price_percent}%), "
                "no detailed scoring table in the text",
                source=idx.locate(keyword) if keyword is not None else None,
                details={"eval_ratio": ratio_dict},
            )
        keyword = _first_keyword(idx.text, ("배점", "평가항목", "평가"))
        if ratio.tech_percent is None and ratio.price_percent is None:
            summary = "Evaluation criteria table not confirmed"
            reasons = ("evaluation weights and scoring table not found",)
        else:
            summary = (
                f"Only partial evaluation weights found (tech {ratio.tech_percent} / price {ratio.price_percent})"
            )
            reasons = ("only one of technical/price weights found", "no detailed scoring table")
        return _check(
            "evaluation_table",
            "?",
            summary,
            reasons=reasons,
            source=idx.locate(keyword) if keyword is not None else None,
            details={"eval_ratio": ratio_dict},
        )

    anchor_offset = lines[anchor][1]
    start = max(0, anchor - 2)
    end = min(len(lines), anchor + 70)
    window = lines[start:end]

    isolated = sum(1 for line, _ in window if _compact(line) in _TABLE_HEADER_TOKENS)
    numeric_lines = [
        (line.strip(), offset)
        for line, offset in window
        if _NUMERIC_ONLY_RE.match(line.strip())
    ]

    total_value: float | int | None = None
    has_total = False
    for position, (line, _offset) in enumerate(window):
        match = _TOTAL_RE.search(line)
        if match:
            total_value = _number(float(match.group(1)))
            has_total = True
            continue
        if _compact(line) in _TOTAL_LINE_TOKENS:
            has_total = True
            for follower, _follower_offset in window[position + 1 : position + 3]:
                stripped = follower.strip()
                if _NUMERIC_ONLY_RE.match(stripped):
                    total_value = _number(float(stripped.replace("점", "").strip()))
                    break

    rows: list[dict[str, Any]] = []
    label: str | None = None
    for line, _offset in window:
        stripped = line.strip()
        if not stripped:
            continue
        if _NUMERIC_ONLY_RE.match(stripped):
            if label is not None:
                rows.append(
                    {"label": label, "weight": _number(float(stripped.replace("점", "").strip()))}
                )
            label = None
            continue
        match = _ROW_WITH_SCORE_RE.match(stripped)
        if match:
            rows.append(
                {"label": collapse_ws(match.group(1))[:60], "weight": _number(float(match.group(2)))}
            )
            label = None
            continue
        if _compact(stripped) in _TABLE_HEADER_TOKENS:
            continue
        if len(stripped) <= 80:
            label = collapse_ws(stripped)[:60]

    details = {
        "eval_ratio": ratio_dict,
        "stated_total": total_value,
        "header_fragments": isolated,
        "bare_number_lines": len(numeric_lines),
        "recovered_rows": rows[:15],
    }

    flattened = isolated >= 2 or len(numeric_lines) >= 3
    if flattened:
        reasons: list[str] = []
        if isolated >= 2:
            reasons.append("table header tokens (평가항목/배점 ...) sit on separate fragment lines")
        if len(numeric_lines) >= 3:
            reasons.append("weight numbers sit on lines separate from their item names")
        return _check(
            "evaluation_table",
            "?",
            "Evaluation criteria table needs review (flattened table)",
            reasons=tuple(reasons),
            source=idx.locate(anchor_offset),
            details=details,
        )

    if has_total and rows:
        return _check(
            "evaluation_table",
            "O",
            f"Evaluation criteria table confirmed ({len(rows)} rows, total {total_value} points)",
            source=idx.locate(anchor_offset),
            details=details,
        )

    return _check(
        "evaluation_table",
        "?",
        "Scoring table structure not confirmed",
        reasons=("table total and row structure could not be verified",),
        source=idx.locate(anchor_offset),
        details=details,
    )


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------


def build_critical_checks(
    text: str,
    *,
    license_hits: list[LicenseHit],
    joint_supply: RuleParse,
    eval_ratio: EvalRatio,
) -> list[CriticalCheck]:
    """Return the four confidence-guarded checks for one notice text."""
    idx = SourceIndex(text)
    return [
        _license_check(idx, license_hits),
        _joint_check(idx, joint_supply),
        _performance_check(idx),
        _evaluation_check(idx, eval_ratio),
    ]
