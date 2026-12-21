"""Joint-supply and subcontracting rule detection."""

from __future__ import annotations

import re
from dataclasses import dataclass

from .models import RuleResult
from .text import split_sentences

_JOINT_KEYWORDS = ("공동수급", "공동도급", "컨소시엄")
_SUBCONTRACT_KEYWORDS = ("하도급",)

_NEGATIVE_PHRASES = (
    "불허",
    "금지",
    "불가",
    "허용하지않",
    "허용되지않",
    "허용안",
    "참여할수없",
    "구성할수없",
    "인정하지않",
    "할수없",
)
_POSITIVE_PHRASES = ("허용", "가능", "인정")
_RESTRICT_PHRASES = ("제한",)

_EVIDENCE_MAX = 200


@dataclass(frozen=True)
class RuleParse:
    result: RuleResult
    conflicts: tuple[str, ...] = ()


def _decide(sentence: str) -> str | None:
    """Classify one sentence. Priority: negation > affirmation > limitation."""
    compact = re.sub(r"\s+", "", sentence)
    if any(phrase in compact for phrase in _NEGATIVE_PHRASES):
        return "not_allowed"
    if any(phrase in compact for phrase in _POSITIVE_PHRASES):
        return "allowed"
    if any(phrase in compact for phrase in _RESTRICT_PHRASES):
        return "restricted"
    return None


def _parse_rule(text: str, keywords: tuple[str, ...]) -> RuleParse:
    decisive: list[tuple[str, str]] = []
    for sentence in split_sentences(text):
        if not any(keyword in sentence for keyword in keywords):
            continue
        status = _decide(sentence)
        if status is not None:
            decisive.append((status, sentence[:_EVIDENCE_MAX]))

    if not decisive:
        return RuleParse(result=RuleResult(status="unspecified", evidence=None))

    first_status, first_evidence = decisive[0]
    conflicts: list[str] = []
    for status, evidence in decisive[1:]:
        if status != first_status and evidence not in conflicts:
            conflicts.append(evidence)
    return RuleParse(
        result=RuleResult(status=first_status, evidence=first_evidence),
        conflicts=tuple(conflicts),
    )


def parse_joint_supply(text: str) -> RuleParse:
    return _parse_rule(text, _JOINT_KEYWORDS)


def parse_subcontracting(text: str) -> RuleParse:
    return _parse_rule(text, _SUBCONTRACT_KEYWORDS)
