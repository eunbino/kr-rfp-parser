from kr_rfp_parser import parse_notice
from kr_rfp_parser.extractors import find_notice_id, notice_id_from_label


def _codes(notice):
    return [issue.code for issue in notice.issues]


def test_alpha_notice_id_with_dash():
    assert find_notice_id("공고번호: R26BK01548732-01") == "R26BK01548732-01"


def test_alpha_notice_id_without_dash_is_uppercased():
    assert find_notice_id("공고번호 r26bk01548732") == "R26BK01548732"


def test_numeric_notice_id():
    assert find_notice_id("공고번호 20261221045-00") == "20261221045-00"


def test_alpha_format_wins_over_numeric():
    text = "접수번호 20261221045-00 / 공고번호 R26BK01548732-01"
    assert find_notice_id(text) == "R26BK01548732-01"


def test_label_value_token_fallback():
    assert notice_id_from_label("ABC-12345") == "ABC-12345"
    assert notice_id_from_label("R26BK01548732-01 (재공고)") == "R26BK01548732-01"
    assert notice_id_from_label("미정") is None


def test_missing_notice_id_is_error():
    text = "공고명: 테스트 용역\n전자입찰서 제출 마감일시: 2026-12-30 10:00\n"
    notice = parse_notice(text)
    assert notice.notice_id is None
    assert "MISSING_NOTICE_ID" in _codes(notice)


def test_invalid_notice_id_label_is_error():
    text = (
        "공고번호 : 미정\n"
        "공고명: 테스트 용역\n"
        "전자입찰서 제출 마감일시: 2026-12-30 10:00\n"
    )
    notice = parse_notice(text)
    assert notice.notice_id is None
    assert "INVALID_NOTICE_ID" in _codes(notice)


def test_colonless_notice_id_line():
    text = (
        "공고번호 R26BK02011987\n"
        "공고명: 사무용품 구매\n"
        "전자입찰서 제출 마감일시: 2026-12-30 10:00\n"
    )
    notice = parse_notice(text)
    assert notice.notice_id == "R26BK02011987"
    assert notice.title == "사무용품 구매"
