from kr_rfp_parser import parse_notice
from kr_rfp_parser.licenses import extract_licenses


def _pairs(text):
    return [(item.code, item.name) for item in extract_licenses(text)]


def test_code_first_plain():
    assert _pairs("업종코드 1468 소프트웨어사업자 보유 업체") == [
        ("1468", "소프트웨어사업자")
    ]


def test_code_first_with_parentheses():
    assert _pairs("1468(소프트웨어사업자)") == [("1468", "소프트웨어사업자")]


def test_name_first_with_parentheses():
    assert _pairs("업종: 소프트웨어사업자(1468), 정보통신공사업(0036)") == [
        ("1468", "소프트웨어사업자"),
        ("0036", "정보통신공사업"),
    ]


def test_particle_after_industry_name_is_trimmed():
    assert _pairs("1468 소프트웨어사업자를 보유한 업체") == [
        ("1468", "소프트웨어사업자")
    ]


def test_descriptive_parenthetical_is_kept():
    assert _pairs("1468 소프트웨어사업자(컴퓨터관련서비스)") == [
        ("1468", "소프트웨어사업자(컴퓨터관련서비스)")
    ]


def test_bare_codes_on_upjong_line():
    assert _pairs("업종코드 : 0036, 0037") == [("0036", None), ("0037", None)]


def test_duplicate_code_is_listed_once():
    text = "1468 소프트웨어사업자 등록\n추가: 1468(소프트웨어사업자)"
    assert _pairs(text) == [("1468", "소프트웨어사업자")]


def test_year_and_dates_are_not_codes():
    text = "2026년 12월 30일 10:00 공고\n2027학년도 사업"
    assert _pairs(text) == []


def test_bare_codes_without_context_are_not_taken():
    assert _pairs("2026년 예산 1468만원") == []


def test_parser_warns_when_no_licenses():
    text = (
        "공고번호: R26BK02011987\n"
        "공고명: 테스트 용역\n"
        "전자입찰서 제출 마감일시: 2026-12-30 10:00\n"
    )
    notice = parse_notice(text)
    assert notice.required_licenses == []
    assert "MISSING_LICENSES" in [i.code for i in notice.issues]


def test_parser_license_dict_shape():
    text = (
        "공고번호: R26BK02011987\n"
        "공고명: 테스트 용역\n"
        "참가자격: 1468 소프트웨어사업자\n"
        "전자입찰서 제출 마감일시: 2026-12-30 10:00\n"
    )
    data = parse_notice(text).to_dict()
    assert data["required_licenses"] == [{"code": "1468", "name": "소프트웨어사업자"}]
