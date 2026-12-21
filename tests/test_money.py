import pytest

from kr_rfp_parser import parse_notice
from kr_rfp_parser.money import (
    AmountParseError,
    base_amount_from_estimate,
    estimate_from_base_amount,
    parse_krw_amount,
    round_won,
)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("180,000,000원", 180_000_000),
        ("금 198,000,000 원 (부가가치세 포함)", 198_000_000),
        ("추정가격 58,000,000원", 58_000_000),
        ("1억 8천만원", 180_000_000),
        ("1억 3,200만 원", 132_000_000),
        ("1억 2천만 원 (VAT 별도)", 120_000_000),
        ("2천5백만원", 25_000_000),
        ("1.5억원", 150_000_000),
        ("320만 5천원", 3_205_000),
        ("(VAT 10% 포함) 1,100,000원", 1_100_000),
    ],
)
def test_parse_krw_amount_variants(text, expected):
    assert parse_krw_amount(text) == expected


@pytest.mark.parametrize("bad", ["", "   ", "금액 미정", "1.5원", "0원", "-100원"])
def test_parse_krw_amount_rejects_invalid(bad):
    with pytest.raises(AmountParseError):
        parse_krw_amount(bad)


def test_round_won_half_up():
    from decimal import Decimal

    assert round_won(Decimal("0.5")) == 1
    assert round_won(Decimal("1.5")) == 2
    assert round_won(Decimal("2.4")) == 2


def test_base_amount_from_estimate():
    assert base_amount_from_estimate(180_000_000) == 198_000_000
    assert base_amount_from_estimate(5) == 6
    assert base_amount_from_estimate(15) == 17


def test_estimate_from_base_amount():
    assert estimate_from_base_amount(220_000_000) == 200_000_000
    for estimate in (1, 5, 15, 25, 1_000, 58_000_000, 180_000_000):
        base = base_amount_from_estimate(estimate)
        assert estimate_from_base_amount(base) == estimate


def test_derives_base_amount_when_only_estimate_present():
    text = (
        "공고번호: R26BK02011987\n"
        "공고명: 테스트 구매\n"
        "추정가격: 58,000,000원\n"
        "전자입찰서 제출 마감일시: 2026-12-30 10:00\n"
    )
    notice = parse_notice(text)
    assert notice.estimated_price_krw == 58_000_000
    assert notice.base_amount_krw == 63_800_000
    assert notice.derived_fields == ["base_amount_krw"]
    assert "MONEY_INCONSISTENT" not in [i.code for i in notice.issues]


def test_derives_estimate_when_only_base_present():
    text = (
        "공고번호: R26BK02011987\n"
        "공고명: 테스트 용역\n"
        "기초금액: 220,000,000원\n"
        "전자입찰서 제출 마감일시: 2026-12-30 10:00\n"
    )
    notice = parse_notice(text)
    assert notice.base_amount_krw == 220_000_000
    assert notice.estimated_price_krw == 200_000_000
    assert notice.derived_fields == ["estimated_price_krw"]


def test_inconsistent_money_reports_warning():
    text = (
        "공고번호: R26BK02011987\n"
        "공고명: 테스트 용역\n"
        "추정가격: 100,000,000원\n"
        "기초금액: 105,000,000원\n"
        "전자입찰서 제출 마감일시: 2026-12-30 10:00\n"
    )
    notice = parse_notice(text)
    issues = {i.code: i for i in notice.issues}
    assert "MONEY_INCONSISTENT" in issues
    assert issues["MONEY_INCONSISTENT"].level == "warning"
    assert "110,000,000" in issues["MONEY_INCONSISTENT"].message


def test_tolerance_of_one_won_is_accepted():
    text = (
        "공고번호: R26BK02011987\n"
        "공고명: 테스트 용역\n"
        "추정가격: 100,000,000원\n"
        "기초금액: 110,000,001원\n"
        "전자입찰서 제출 마감일시: 2026-12-30 10:00\n"
    )
    notice = parse_notice(text)
    assert "MONEY_INCONSISTENT" not in [i.code for i in notice.issues]


def test_invalid_amount_reports_error_once():
    text = (
        "공고번호: R26BK02011987\n"
        "공고명: 테스트 용역\n"
        "추정가격: 미정\n"
        "전자입찰서 제출 마감일시: 2026-12-30 10:00\n"
    )
    notice = parse_notice(text)
    codes = [i.code for i in notice.issues]
    assert codes.count("INVALID_AMOUNT") == 1
    assert "MISSING_PRICE" not in codes


def test_missing_both_prices_reports_error():
    text = (
        "공고번호: R26BK02011987\n"
        "공고명: 테스트 용역\n"
        "전자입찰서 제출 마감일시: 2026-12-30 10:00\n"
    )
    notice = parse_notice(text)
    assert "MISSING_PRICE" in [i.code for i in notice.issues]
