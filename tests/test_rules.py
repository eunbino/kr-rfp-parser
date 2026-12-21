from kr_rfp_parser import parse_notice
from kr_rfp_parser.rules import parse_joint_supply, parse_subcontracting


def test_joint_supply_not_allowed():
    result = parse_joint_supply("공동수급 : 공동수급체 구성은 불허합니다.")
    assert result.result.status == "not_allowed"
    assert "불허" in result.result.evidence


def test_joint_supply_allowed():
    result = parse_joint_supply("공동수급을 허용합니다.")
    assert result.result.status == "allowed"


def test_joint_supply_consortium_keyword():
    result = parse_joint_supply("컨소시엄 구성을 인정합니다.")
    assert result.result.status == "allowed"


def test_joint_supply_restricted():
    result = parse_joint_supply("공동수급은 제한합니다.")
    assert result.result.status == "restricted"


def test_joint_supply_unspecified():
    result = parse_joint_supply("공동수급에 관한 사항은 별도 안내합니다.")
    assert result.result.status == "unspecified"
    assert result.result.evidence is None


def test_subcontracting_allowed():
    result = parse_subcontracting("하도급은 허용합니다.")
    assert result.result.status == "allowed"


def test_subcontracting_negation_phrase():
    result = parse_subcontracting("하도급은 허용하지 않습니다.")
    assert result.result.status == "not_allowed"


def test_subcontracting_prohibited():
    result = parse_subcontracting("재하도급을 금지합니다.")
    assert result.result.status == "not_allowed"


def test_subcontracting_restricted():
    result = parse_subcontracting("하도급은 제한합니다.")
    assert result.result.status == "restricted"


def test_local_restriction_word_does_not_block_allowed():
    result = parse_joint_supply("공동수급 허용, 다만 지역제한을 적용합니다.")
    assert result.result.status == "allowed"


def test_conflicting_sentences_are_reported():
    result = parse_joint_supply("공동수급을 허용합니다.\n공동수급은 불허합니다.")
    assert result.result.status == "allowed"
    assert len(result.conflicts) == 1
    assert "불허" in result.conflicts[0]


def test_parser_warns_on_conflict_and_unspecified():
    text = (
        "공고번호: R26BK02011987\n"
        "공고명: 테스트 용역\n"
        "공동수급을 허용합니다.\n"
        "공동수급은 불허합니다.\n"
        "하도급에 관한 사항은 해당 없음\n"
        "전자입찰서 제출 마감일시: 2026-12-30 10:00\n"
    )
    notice = parse_notice(text)
    issues = {(i.code, i.field) for i in notice.issues}
    assert ("RULE_CONFLICT", "joint_supply") in issues
    assert ("RULE_UNSPECIFIED", "subcontracting") in issues
    assert notice.joint_supply.status == "allowed"
    assert notice.subcontracting.status == "unspecified"


def test_evidence_is_truncated_to_200_chars():
    long_sentence = "공동수급 허용 " + ("가" * 300)
    result = parse_joint_supply(long_sentence)
    assert len(result.result.evidence) == 200
