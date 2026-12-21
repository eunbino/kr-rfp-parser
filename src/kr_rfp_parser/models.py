"""Result models for parsed bid notices."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

SCHEMA_VERSION = "1.0"


@dataclass(frozen=True)
class ParseIssue:
    """A single validation finding.

    ``level`` is either ``"error"`` (a required field could not be parsed)
    or ``"warning"`` (parsed, but needs a human look).
    """

    level: str
    code: str
    field: str
    message: str

    def to_dict(self) -> dict[str, str]:
        return {
            "level": self.level,
            "code": self.code,
            "field": self.field,
            "message": self.message,
        }


@dataclass(frozen=True)
class EvalRatio:
    """Technical / price evaluation weights in percent."""

    tech_percent: float | int | None = None
    price_percent: float | int | None = None

    def to_dict(self) -> dict[str, float | int | None]:
        return {
            "tech_percent": self.tech_percent,
            "price_percent": self.price_percent,
        }


@dataclass(frozen=True)
class RequiredLicense:
    """A KONEPS industry code listed under participation requirements."""

    code: str
    name: str | None = None

    def to_dict(self) -> dict[str, str | None]:
        return {"code": self.code, "name": self.name}


@dataclass(frozen=True)
class RuleResult:
    """Joint supply or subcontracting rule.

    ``status`` is one of ``allowed``, ``not_allowed``, ``restricted`` or
    ``unspecified``.
    """

    status: str = "unspecified"
    evidence: str | None = None

    def to_dict(self) -> dict[str, str | None]:
        return {"status": self.status, "evidence": self.evidence}


@dataclass
class RfpNotice:
    """Structured view of one bid notice."""

    notice_id: str | None = None
    title: str | None = None
    agency: str | None = None
    demand_agency: str | None = None
    estimated_price_krw: int | None = None
    base_amount_krw: int | None = None
    derived_fields: list[str] = field(default_factory=list)
    eval_ratio: EvalRatio = field(default_factory=EvalRatio)
    required_licenses: list[RequiredLicense] = field(default_factory=list)
    joint_supply: RuleResult = field(default_factory=RuleResult)
    subcontracting: RuleResult = field(default_factory=RuleResult)
    deadline: str | None = None
    deadline_raw: str | None = None
    issues: list[ParseIssue] = field(default_factory=list)
    schema_version: str = SCHEMA_VERSION

    def has_errors(self) -> bool:
        return any(issue.level == "error" for issue in self.issues)

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "notice_id": self.notice_id,
            "title": self.title,
            "agency": self.agency,
            "demand_agency": self.demand_agency,
            "estimated_price_krw": self.estimated_price_krw,
            "base_amount_krw": self.base_amount_krw,
            "derived_fields": list(self.derived_fields),
            "eval_ratio": self.eval_ratio.to_dict(),
            "required_licenses": [item.to_dict() for item in self.required_licenses],
            "rules": {
                "joint_supply": self.joint_supply.to_dict(),
                "subcontracting": self.subcontracting.to_dict(),
            },
            "deadline": self.deadline,
            "deadline_raw": self.deadline_raw,
            "issues": [issue.to_dict() for issue in self.issues],
        }
