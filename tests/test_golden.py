"""Fixture-level golden tests.

The expected JSON in ``benchmarks/expected/`` was labeled by hand from the
fixture text. These tests fail when the parser drifts from those answers.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from kr_rfp_parser import parse_notice_dict

REPO_ROOT = Path(__file__).resolve().parents[1]
EXPECTED_DIR = REPO_ROOT / "benchmarks" / "expected"
FIXTURES_DIR = REPO_ROOT / "fixtures"

EXPECTED_FILES = sorted(EXPECTED_DIR.glob("*.json"))


def _prediction(data: dict) -> dict:
    return {
        "notice_id": data["notice_id"],
        "title": data["title"],
        "agency": data["agency"],
        "demand_agency": data["demand_agency"],
        "estimated_price_krw": data["estimated_price_krw"],
        "base_amount_krw": data["base_amount_krw"],
        "tech_percent": data["eval_ratio"]["tech_percent"],
        "price_percent": data["eval_ratio"]["price_percent"],
        "license_codes": [item["code"] for item in data["required_licenses"]],
        "joint_supply": data["rules"]["joint_supply"]["status"],
        "subcontracting": data["rules"]["subcontracting"]["status"],
        "deadline": data["deadline"],
    }


@pytest.mark.parametrize(
    "expected_path", EXPECTED_FILES, ids=[p.stem for p in EXPECTED_FILES]
)
def test_fixture_matches_expected(expected_path: Path) -> None:
    expected = json.loads(expected_path.read_text(encoding="utf-8"))
    text = (FIXTURES_DIR / expected["fixture"]).read_text(encoding="utf-8-sig")
    prediction = _prediction(parse_notice_dict(text))
    for field, value in prediction.items():
        assert value == expected[field], f"{expected['fixture']}: {field}"
