import json

from kr_rfp_parser import parse_notice, parse_notice_dict
from kr_rfp_parser.models import SCHEMA_VERSION

# The fixtures are fictional notices that follow the KONEPS text layout.
# Agency names and notice numbers do not refer to real procurements.


def test_fixture_software_bid(fixtures_dir):
    text = (fixtures_dir / "sample_software_bid.txt").read_text(encoding="utf-8")
    data = parse_notice_dict(text)
    assert data["schema_version"] == SCHEMA_VERSION
    assert data["notice_id"] == "R26BK01548732-01"
    assert data["title"] == "2027년 민원포털 통합 유지관리 용역"
    assert data["agency"] == "한빛시청 정보통신과"
    assert data["demand_agency"] == "한빛시청 민원봉사과"
    assert data["estimated_price_krw"] == 180_000_000
    assert data["base_amount_krw"] == 198_000_000
    assert data["derived_fields"] == []
    assert data["eval_ratio"] == {"tech_percent": 80, "price_percent": 20}
    assert data["required_licenses"] == [
        {"code": "1468", "name": "소프트웨어사업자"}
    ]
    assert data["rules"]["joint_supply"]["status"] == "not_allowed"
    assert data["rules"]["subcontracting"]["status"] == "allowed"
    assert data["deadline"] == "2026-12-30T10:00:00"
    assert data["issues"] == []


def test_fixture_service_consortium(fixtures_dir):
    text = (fixtures_dir / "sample_service_consortium.txt").read_text(encoding="utf-8")
    data = parse_notice_dict(text)
    assert data["notice_id"] == "20261221045-00"
    assert data["title"] == "2027년 도서관 자료관리시스템 구축 용역"
    assert data["agency"] == "다온교육청 시설지원과"
    assert data["demand_agency"] == "다온교육청 소속 공공도서관"
    assert data["base_amount_krw"] == 220_000_000
    assert data["estimated_price_krw"] == 200_000_000
    assert data["derived_fields"] == ["estimated_price_krw"]
    assert data["eval_ratio"] == {"tech_percent": 70, "price_percent": 30}
    assert data["required_licenses"] == [
        {"code": "1468", "name": "소프트웨어사업자"},
        {"code": "0036", "name": "정보통신공사업"},
    ]
    assert data["rules"]["joint_supply"]["status"] == "allowed"
    assert data["rules"]["subcontracting"]["status"] == "not_allowed"
    assert data["deadline"] == "2027-01-08T17:00:00"
    assert data["issues"] == []


def test_fixture_goods_price_only(fixtures_dir):
    text = (fixtures_dir / "sample_goods_price_only.txt").read_text(encoding="utf-8")
    data = parse_notice_dict(text)
    assert data["notice_id"] == "R26BK02011987"
    assert data["title"] == "2026년 사무용 노트북 40대 구매"
    assert data["agency"] == "한빛시청 총무과"
    assert data["demand_agency"] is None
    assert data["estimated_price_krw"] == 58_000_000
    assert data["base_amount_krw"] == 63_800_000
    assert data["derived_fields"] == ["base_amount_krw"]
    assert data["eval_ratio"] == {"tech_percent": 0, "price_percent": 100}
    assert data["required_licenses"] == []
    assert data["rules"]["joint_supply"]["status"] == "not_allowed"
    assert data["rules"]["subcontracting"]["status"] == "unspecified"
    assert data["deadline"] == "2027-01-05T14:00:00"
    assert [(i["code"], i["level"]) for i in data["issues"]] == [
        ("MISSING_LICENSES", "warning"),
        ("RULE_UNSPECIFIED", "warning"),
    ]


def test_fixture_noisy_notice(fixtures_dir):
    text = (fixtures_dir / "sample_noisy_notice.txt").read_text(encoding="utf-8")
    data = parse_notice_dict(text)
    assert data["notice_id"] == "R26BK03112233-02"
    assert data["title"] == "2027학년도 교육행정시스템 운영 및 기능개선 용역"
    assert data["agency"] == "다온교육청"
    assert data["demand_agency"] == "다온교육청 교육정보과"
    assert data["estimated_price_krw"] == 120_000_000
    assert data["base_amount_krw"] == 132_000_000
    assert data["eval_ratio"] == {"tech_percent": 90, "price_percent": 10}
    assert data["required_licenses"] == [
        {"code": "1468", "name": "소프트웨어사업자"},
        {"code": "0036", "name": "정보통신공사업"},
    ]
    assert data["rules"]["joint_supply"]["status"] == "allowed"
    assert data["rules"]["subcontracting"]["status"] == "not_allowed"
    assert data["deadline"] == "2027-01-12T10:30:00"
    assert data["issues"] == []


def test_empty_document_reports_required_errors():
    notice = parse_notice("")
    codes = {issue.code for issue in notice.issues}
    assert {
        "MISSING_NOTICE_ID",
        "MISSING_TITLE",
        "MISSING_DEADLINE",
        "MISSING_PRICE",
        "MISSING_AGENCY",
        "MISSING_EVAL_RATIO",
        "MISSING_LICENSES",
        "RULE_UNSPECIFIED",
    } <= codes
    assert notice.has_errors() is True
    assert notice.derived_fields == []


def test_fullwidth_characters_are_normalized():
    text = (
        "공고번호：R26BK03112233-02\n"
        "공고명：２０２７년 테스트 용역\n"
        "발주기관：다온교육청\n"
        "추정가격：１２０，０００，０００원\n"
        "기술평가 비율：８０％\n"
        "가격평가 비율：２０％\n"
        "전자입찰서 제출 마감일시：２０２７－０１－１２ １０：３０\n"
    )
    notice = parse_notice(text)
    assert notice.notice_id == "R26BK03112233-02"
    assert notice.title == "2027년 테스트 용역"
    assert notice.estimated_price_krw == 120_000_000
    assert notice.base_amount_krw == 132_000_000
    assert notice.eval_ratio.tech_percent == 80
    assert notice.eval_ratio.price_percent == 20
    assert notice.deadline == "2027-01-12T10:30:00"
    assert not notice.has_errors()


def test_parsing_is_deterministic_and_json_serializable(fixtures_dir):
    text = (fixtures_dir / "sample_software_bid.txt").read_text(encoding="utf-8")
    first = parse_notice(text).to_dict()
    second = parse_notice(text).to_dict()
    assert first == second
    dumped = json.dumps(first, ensure_ascii=False)
    assert json.loads(dumped) == first
