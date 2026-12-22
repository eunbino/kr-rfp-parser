"""Joint-supply and subcontracting rule detection."""

from __future__ import annotations

import re
from dataclasses import dataclass

from .models import RuleResult
from .text import split_sentences_with_offsets

_JOINT_KEYWORDS = ("공동수급", "공동도급", "컨소시엄")
_SUBCONTRACT_KEYWORDS = ("하도급",)

_NEGATIVE_PATTERNS = (
    r"불허",
    r"금지",
    r"불가(?!피)",
    r"허용하지않",
    r"허용되지않",
    r"허용안(?!내)",
    r"참여할수없",
    r"구성할수없",
    r"인정하지않",
    r"할수없",
)
_POSITIVE_PATTERNS = (r"허용", r"가능", r"인정")
_RESTRICT_PATTERNS = (r"제한",)

_NEGATIVE_RES = tuple(re.compile(pattern) for pattern in _NEGATIVE_PATTERNS)
_POSITIVE_RES = tuple(re.compile(pattern) for pattern in _POSITIVE_PATTERNS)
_RESTRICT_RES = tuple(re.compile(pattern) for pattern in _RESTRICT_PATTERNS)

_EVIDENCE_MAX = 200


@dataclass(frozen=True)
class RuleDecision:
    """One sentence that decided the rule status, with its offset."""

    status: str
    sentence: str
    offset: int


@dataclass(frozen=True)
class RuleParse:
    result: RuleResult
    conflicts: tuple[str, ...] = ()
    decisions: tuple[RuleDecision, ...] = ()


def _has_positive(compact: str) -> bool:
    for pattern in _POSITIVE_RES:
        for match in pattern.finditer(compact):
            if match.group(0) == "인정":
                # "개인정보" contains 인정; "실적 ... 인정" is a scoring clause,
                # not a statement that joint supply is allowed.
                if match.start() > 0 and compact[match.start() - 1] == "개":
                    continue
                if "실적" in compact and not any(
                    key in compact for key in ("허용", "참여", "구성", "가능")
                ):
                    continue
            return True
    return False


def _decide(sentence: str) -> str | None:
    """Classify one sentence. Priority: negation > affirmation > limitation."""
    compact = re.sub(r"\s+", "", sentence)
    if any(pattern.search(compact) for pattern in _NEGATIVE_RES):
        return "not_allowed"
    if _has_positive(compact):
        return "allowed"
    if any(pattern.search(compact) for pattern in _RESTRICT_RES):
        return "restricted"
    return None


def _parse_rule(text: str, keywords: tuple[str, ...]) -> RuleParse:
    decisive: list[RuleDecision] = []
    for sentence, offset in split_sentences_with_offsets(text):
        if not any(keyword in sentence for keyword in keywords):
            continue
        status = _decide(sentence)
        if status is not None:
            decisive.append(
                RuleDecision(
                    status=status,
                    sentence=sentence[:_EVIDENCE_MAX],
                    offset=offset,
                )
            )

    if not decisive:
        return RuleParse(result=RuleResult(status="unspecified", evidence=None))

    first_status = decisive[0].status
    first_evidence = decisive[0].sentence
    conflicts: list[str] = []
    for decision in decisive[1:]:
        if decision.status != first_status and decision.sentence not in conflicts:
            conflicts.append(decision.sentence)
    return RuleParse(
        result=RuleResult(status=first_status, evidence=first_evidence),
        conflicts=tuple(conflicts),
        decisions=tuple(decisive),
    )


def parse_joint_supply(text: str) -> RuleParse:
    return _parse_rule(text, _JOINT_KEYWORDS)


def parse_subcontracting(text: str) -> RuleParse:
    return _parse_rule(text, _SUBCONTRACT_KEYWORDS)
