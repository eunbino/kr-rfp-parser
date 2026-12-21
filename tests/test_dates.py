from datetime import datetime

from kr_rfp_parser import parse_notice
from kr_rfp_parser.dates import parse_deadline


def _codes(notice):
    return [issue.code for issue in notice.issues]


def test_dot_format_with_weekday_annotation():
    parsed = parse_deadline("2026. 12. 30. (수) 10:00")
    assert parsed.value == datetime(2026, 12, 30, 10, 0)
    assert parsed.has_time is True
    assert parsed.weekday_matches is True
    assert parsed.to_iso() == "2026-12-30T10:00:00"


def test_hyphen_format():
    parsed = parse_deadline("2027-01-08 17:00")
    assert parsed.to_iso() == "2027-01-08T17:00:00"


def test_slash_format():
    parsed = parse_deadline("2026/12/30 09:05")
    assert parsed.to_iso() == "2026-12-30T09:05:00"


def test_korean_afternoon_hour():
    parsed = parse_deadline("2027년 1월 5일 오후 2시")
    assert parsed.to_iso() == "2027-01-05T14:00:00"


def test_korean_morning_with_minutes():
    parsed = parse_deadline("2027년 1월 12일 오전 10시 30분")
    assert parsed.to_iso() == "2027-01-12T10:30:00"


def test_korean_midnight_and_noon():
    assert parse_deadline("2026년 12월 31일 오전 12시").to_iso() == "2026-12-31T00:00:00"
    assert parse_deadline("2026년 12월 31일 오후 12시").to_iso() == "2026-12-31T12:00:00"


def test_date_only_has_no_time():
    parsed = parse_deadline("2026-12-30")
    assert parsed.has_time is False
    assert parsed.to_iso() == "2026-12-30"


def test_invalid_calendar_date_returns_none():
    assert parse_deadline("2026-02-30 10:00") is None


def test_invalid_hour_returns_none():
    assert parse_deadline("2026-12-30 25:00") is None


def test_weekday_mismatch_warning():
    text = (
        "공고번호: R26BK02011987\n"
        "공고명: 테스트 용역\n"
        "전자입찰서 제출 마감일시: 2026. 12. 30. (목) 10:00\n"
    )
    notice = parse_notice(text)
    assert notice.deadline == "2026-12-30T10:00:00"
    assert "WEEKDAY_MISMATCH" in _codes(notice)


def test_date_only_deadline_warning():
    text = (
        "공고번호: R26BK02011987\n"
        "공고명: 테스트 용역\n"
        "전자입찰서 제출 마감일시: 2026-12-30\n"
    )
    notice = parse_notice(text)
    assert notice.deadline == "2026-12-30"
    assert "DEADLINE_TIME_MISSING" in _codes(notice)


def test_missing_deadline_is_error():
    text = "공고번호: R26BK02011987\n공고명: 테스트 용역\n"
    notice = parse_notice(text)
    assert notice.deadline is None
    assert "MISSING_DEADLINE" in _codes(notice)


def test_invalid_deadline_label_is_error():
    text = (
        "공고번호: R26BK02011987\n"
        "공고명: 테스트 용역\n"
        "전자입찰서 제출 마감일시: 공고문 참조\n"
    )
    notice = parse_notice(text)
    assert notice.deadline is None
    assert "INVALID_DEADLINE" in _codes(notice)


def test_fallback_scan_picks_deadline_and_ignores_opening_and_notice_close():
    text = (
        "공고번호: R26BK02011987\n"
        "공고명: 테스트 용역\n"
        "공고마감일시: 2026. 12. 28. 18:00\n"
        "개찰일시: 2026. 12. 30. 11:00\n"
        "입찰서 제출 마감은 2026. 12. 30. 10:00입니다.\n"
    )
    notice = parse_notice(text)
    assert notice.deadline == "2026-12-30T10:00:00"


def test_multiline_label_value():
    text = (
        "공고번호: R26BK02011987\n"
        "공고명: 테스트 용역\n"
        "전자입찰서 제출 마감일시\n"
        "  2027. 01. 12. (화) 오전 10시 30분\n"
    )
    notice = parse_notice(text)
    assert notice.deadline == "2027-01-12T10:30:00"
    assert notice.deadline_raw == "2027. 01. 12. (화) 오전 10시 30분"
