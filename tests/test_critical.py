"""Tests for the confidence-guarded critical checks (O / X / ?)."""

import json

from kr_rfp_parser import parse_notice, parse_notice_dict
from kr_rfp_parser.licenses import extract_license_hits, extract_licenses
from kr_rfp_parser.rules import parse_joint_supply
from kr_rfp_parser.text import split_sentences, split_sentences_with_offsets


def _checks(data):
    return {item["item"]: item for item in data["critical_checks"]}


BASE = (
    "공고번호: R26BK02011987\n"
    "공고명: 2027년 테스트 시스템 구축 용역\n"
    "발주기관: 한빛시청\n"
    "추정가격: 100,000,000원\n"
    "기술평가 비율: 90%\n"
    "가격평가 비율: 10%\n"
    "전자입찰서 제출 마감일시: 2026-12-30 10:00\n"
)


# ---------------------------------------------------------------------------
# Fixtures: clean notices stay definite (no "?").
# ---------------------------------------------------------------------------


def test_clean_fixtures_need_no_review(fixtures_dir):
    for name in (
        "sample_software_bid.txt",
        "sample_service_consortium.txt",
        "sample_goods_price_only.txt",
        "sample_noisy_notice.txt",
    ):
        data = parse_notice_dict((fixtures_dir / name).read_text(encoding="utf-8"))
        checks = _checks(data)
        assert set(checks) == {
            "participation_license",
            "joint_supply",
            "performance_scope",
            "evaluation_table",
        }
        for item, check in checks.items():
            assert check["verdict"] in ("O", "X"), (name, item, check["reasons"])
            assert check["needs_review"] is False
        assert data["needs_review"] is False
        assert not any(i["code"].startswith("REVIEW_") for i in data["issues"])


def test_schema_version_and_dict_shape(fixtures_dir):
    data = parse_notice_dict(
        (fixtures_dir / "sample_software_bid.txt").read_text(encoding="utf-8")
    )
    assert data["schema_version"] == "1.1"
    assert isinstance(data["needs_review"], bool)
    for check in data["critical_checks"]:
        assert set(check) == {
            "item",
            "label",
            "verdict",
            "needs_review",
            "summary",
            "reasons",
            "source",
            "details",
        }
    json.dumps(data, ensure_ascii=False)


# ---------------------------------------------------------------------------
# 4) Evaluation table: flattened tables must become "?" with a source pointer.
# ---------------------------------------------------------------------------

FLATTENED_EVAL_TABLE = (
    BASE
    + "\f"
    + "5. 기술평가 항목 및 배점\n"
    + "구분\n"
    + "평가항목\n"
    + "배점\n"
    + "정량평가\n"
    + "경영상태\n"
    + "10\n"
    + "유사사업 수행실적\n"
    + "10\n"
    + "정성평가\n"
    + "사업 이해도\n"
    + "20\n"
    + "추진 전략\n"
    + "20\n"
    + "합계\n"
    + "100\n"
)


def test_flattened_eval_table_needs_review_with_location():
    notice = parse_notice(FLATTENED_EVAL_TABLE)
    check = _checks(notice.to_dict())["evaluation_table"]
    assert check["verdict"] == "?"
    assert check["needs_review"] is True
    assert check["reasons"]
    assert any(
        "table" in reason or "header" in reason or "weight" in reason
        for reason in check["reasons"]
    )
    source = check["source"]
    assert source["page"] == 2
    assert source["line"] > 0
    assert source["snippet"]
    assert source["section"] is None or isinstance(source["section"], str)
    assert check["details"]["header_fragments"] >= 2
    assert check["details"]["bare_number_lines"] >= 3
    # Best-effort recovered rows stay in details only; the verdict is not "O".
    assert check["details"]["recovered_rows"]

    review_issues = [i for i in notice.issues if i.code == "REVIEW_EVALUATION_TABLE"]
    assert len(review_issues) == 1
    assert review_issues[0].level == "warning"
    assert review_issues[0].field == "critical_checks.evaluation_table"
    assert "p.2" in review_issues[0].message
    assert "needs review (?)" in review_issues[0].message


def test_single_line_ratio_without_table_is_confirmed():
    text = BASE + "평가 : 기술평가 90점, 가격평가 10점\n"
    data = parse_notice_dict(text)
    check = _checks(data)["evaluation_table"]
    assert check["verdict"] == "O"
    assert "90" in check["summary"] and "10" in check["summary"]


def test_missing_ratio_and_table_needs_review():
    text = (
        "공고번호: R26BK02011987\n"
        "공고명: 2027년 테스트 용역\n"
    )
    data = parse_notice_dict(text)
    check = _checks(data)["evaluation_table"]
    assert check["verdict"] == "?"
    assert check["reasons"]


# ---------------------------------------------------------------------------
# 2) Joint supply: qualified or conflicting sentences become "?".
# ---------------------------------------------------------------------------


def test_joint_supply_qualified_negation_needs_review():
    text = (
        BASE
        + "가. 공동수급체 구성\n"
        + "ㅇ (공동수급방식) 공동이행방식을 적용하며, 분담이행방식은 불허합니다.\n"
        + "ㅇ 본 사업은 공동수급을 허용하며, 구성원은 5개 이내로 구성합니다.\n"
    )
    data = parse_notice_dict(text)
    check = _checks(data)["joint_supply"]
    assert check["verdict"] == "?"
    assert check["reasons"]
    assert check["source"]["line"] > 0
    assert CHECK_REVIEW_MESSAGE(data, "REVIEW_JOINT_SUPPLY")


def CHECK_REVIEW_MESSAGE(data, code):
    return any(
        i["code"] == code and "needs review (?)" in i["message"] for i in data["issues"]
    )


def test_joint_supply_conflicting_sentences_needs_review():
    text = BASE + "공동수급을 허용합니다.\n공동수급은 불허합니다.\n"
    data = parse_notice_dict(text)
    check = _checks(data)["joint_supply"]
    assert check["verdict"] == "?"
    assert any("conflict" in reason for reason in check["reasons"])


def test_joint_supply_clear_sentence_is_confirmed():
    text = BASE + "공동수급 : 공동수급체 구성은 불허합니다.\n"
    data = parse_notice_dict(text)
    assert _checks(data)["joint_supply"]["verdict"] == "X"
    text = BASE + "공동수급 : 공동수급 허용\n"
    data = parse_notice_dict(text)
    assert _checks(data)["joint_supply"]["verdict"] == "O"


def test_joint_supply_form_line_only_needs_review():
    text = BASE + "공동수급협정서를 제출하여야 합니다.\n"
    data = parse_notice_dict(text)
    check = _checks(data)["joint_supply"]
    assert check["verdict"] == "?"
    assert check["needs_review"] is True


def test_personal_info_is_not_positive_joint_supply_evidence():
    # "개인정보" contains "인정" — it must not count as an allowance phrase.
    result = parse_joint_supply("학생 개인정보 보호를 위해 공동수급과 하도급(재")
    assert result.result.status == "unspecified"
    result = parse_joint_supply("개인정보 보호를 위해 공동수급은 허용하지 않습니다.")
    assert result.result.status == "not_allowed"


def test_performance_scoring_clause_is_not_joint_supply_allowance():
    result = parse_joint_supply("공동수급으로 이행한 실적은 해당 회사의 실적만을 인정한다.")
    assert result.result.status == "unspecified"


# ---------------------------------------------------------------------------
# 1) Participation licence codes.
# ---------------------------------------------------------------------------


def test_bare_year_is_not_an_industry_code():
    text = "2026학년도 사업 참여자 신원 및 자격 확인\n업종 관련 자격: 2026학년도 사업"
    assert extract_licenses(text) == []


def test_labeled_industry_code_resolves_name_across_line_break():
    text = "소프트웨어사업자(컴퓨터관련\n서비스사업, 업종코드:1468)으로 입찰참가자격을 등록한 업체"
    hits = extract_license_hits(text)
    assert [(h.code, h.name, h.kind) for h in hits] == [
        ("1468", "소프트웨어사업자(컴퓨터관련서비스사업)", "labeled")
    ]
    data = parse_notice_dict(BASE + text + "\n")
    check = _checks(data)["participation_license"]
    assert check["verdict"] == "O"
    assert "1468" in check["summary"]
    assert "소프트웨어사업자" in check["summary"]


def test_two_codes_keep_their_own_names():
    text = (
        "소프트웨어사업자(디지털콘텐츠개발서비스사업)(업종코드: 1469)와 "
        "(컴퓨터관련서비스사업)(업종코드: 1468)을 모두 등록한 자"
    )
    hits = extract_license_hits(text)
    assert [(h.code, h.name) for h in hits] == [
        ("1469", "소프트웨어사업자(디지털콘텐츠개발서비스사업)"),
        ("1468", "컴퓨터관련서비스사업"),
    ]


def test_license_alternative_condition_is_flagged_in_summary():
    text = BASE + "- 컴퓨터 관련 서비스사업(업종코드 : 1468) 또는 패키지 소프트웨어 개발공급사업(업종코드 : 1426)\n"
    data = parse_notice_dict(text)
    check = _checks(data)["participation_license"]
    assert check["verdict"] == "O"
    assert check["details"]["alternatives"] is True
    assert "alternative" in check["summary"]


def test_bare_codes_only_need_review():
    text = BASE + "업종코드 : 0036, 0037\n"
    data = parse_notice_dict(text)
    check = _checks(data)["participation_license"]
    assert check["verdict"] == "?"
    assert check["reasons"]
    assert check["details"]["bare_codes"] == ["0036", "0037"]


def test_license_keyword_without_code_needs_review():
    text = BASE + "나. 소프트웨어사업자(컴퓨터관련서비스)로 신고한 업체\n"
    data = parse_notice_dict(text)
    check = _checks(data)["participation_license"]
    assert check["verdict"] == "?"
    assert check["source"]["line"] > 0
    assert CHECK_REVIEW_MESSAGE(data, "REVIEW_PARTICIPATION_LICENSE")


# ---------------------------------------------------------------------------
# 3) Performance scope.
# ---------------------------------------------------------------------------


def test_startup_seven_year_clause_is_not_a_performance_conflict():
    text = (
        BASE
        + "입찰공고일 기준 최근 3년간 유사사업 수행실적을 평가한다.\n"
        + "추정가격이 고시금액 미만인 입찰에서 입찰공고일을 기준으로 최근 7년 이내에 "
        + "사업을 개시한 창업기업에 대해서는 최근 7년간 사업수행실적을 합산 적용한다.\n"
    )
    data = parse_notice_dict(text)
    check = _checks(data)["performance_scope"]
    assert check["verdict"] == "O"
    assert check["details"]["period_years"] == [3]


def test_performance_period_conflict_needs_review():
    text = (
        BASE
        + "입찰참가자격: 최근 3년간 유사사업 수행실적을 평가한다.\n"
        + "정량평가: 최근 5년간 유사사업 수행실적을 평가한다.\n"
    )
    data = parse_notice_dict(text)
    check = _checks(data)["performance_scope"]
    assert check["verdict"] == "?"
    assert any("period" in reason for reason in check["reasons"])
    assert check["details"]["period_years"] == [3, 5]
    assert "3" in check["summary"] and "5" in check["summary"]


def test_performance_scope_in_short_table_fragment_needs_review():
    text = (
        BASE
        + "구분\n"
        + "평가항목\n"
        + "배점\n"
        + "10\n"
        + "최근 3년간 유사사업 실적\n"
        + "5\n"
        + "5\n"
        + "합계\n"
        + "100\n"
    )
    data = parse_notice_dict(text)
    check = _checks(data)["performance_scope"]
    assert check["verdict"] == "?"
    assert check["needs_review"] is True


def test_performance_absent_is_confirmed_absent():
    data = parse_notice_dict(BASE)
    check = _checks(data)["performance_scope"]
    assert check["verdict"] == "X"
    assert CHECK_REVIEW_MESSAGE(data, "REVIEW_PERFORMANCE_SCOPE") is False


def test_performance_mention_without_scope_needs_review():
    text = BASE + "제출서류: 실적증명서 1부, 사업자등록증 1부\n"
    data = parse_notice_dict(text)
    check = _checks(data)["performance_scope"]
    assert check["verdict"] == "?"
    assert check["reasons"]
    assert CHECK_REVIEW_MESSAGE(data, "REVIEW_PERFORMANCE_SCOPE")


# ---------------------------------------------------------------------------
# Source location: page via form feed, section heading and snippet.
# ---------------------------------------------------------------------------


def test_split_sentences_with_offsets_matches_plain_splitter():
    text = "첫 문장입니다. 2026. 12. 30. 10:00 마감; 둘째 문장\n셋째 문장입니다"
    parts = split_sentences_with_offsets(text)
    assert [part for part, _offset in parts] == split_sentences(text)
    for part, offset in parts:
        assert text[offset : offset + len(part)] == part


def test_cli_json_includes_critical_checks(fixtures_dir, capsys):
    from kr_rfp_parser.cli import main

    code = main(["parse", str(fixtures_dir / "sample_software_bid.txt")])
    data = json.loads(capsys.readouterr().out)
    assert code == 0
    assert len(data["critical_checks"]) == 4
    assert data["needs_review"] is False


def test_source_location_reports_page_section_and_snippet():
    text = (
        BASE
        + "\f"
        + "3. 입찰 참가자격\n"
        + "가. 업종 요건은 별도 확인이 필요합니다.\n"
        + "나. 인정 여부: 업종 관련 서류 참조\n"
    )
    notice = parse_notice(text)
    check = _checks(notice.to_dict())["participation_license"]
    assert check["verdict"] == "?"
    source = check["source"]
    assert source["page"] == 2
    assert source["line"] >= 8
    assert source["section"] is not None
    assert "입찰 참가자격" in source["section"] or "업종 요건" in source["section"]
    assert source["snippet"]
