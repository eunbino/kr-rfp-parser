import pytest

from kr_rfp_parser import parse_notice
from kr_rfp_parser.ratios import LabeledRatio, parse_eval_ratio


def _notice_with_ratio(ratio_text: str):
    return parse_notice(
        "공고번호: R26BK02011987\n"
        "공고명: 테스트 용역\n"
        "추정가격: 100,000,000원\n"
        "전자입찰서 제출 마감일시: 2026-12-30 10:00\n"
        + ratio_text
    )


def test_percent_form():
    result = parse_eval_ratio("기술 80%, 가격 20%")
    assert result.ratio.tech_percent == 80
    assert result.ratio.price_percent == 20
    assert result.scaled is False


def test_ratio_form_7_to_3_is_scaled_by_ten():
    result = parse_eval_ratio("기술:가격 = 7:3")
    assert result.ratio.tech_percent == 70
    assert result.ratio.price_percent == 30
    assert result.scaled is False


def test_ratio_form_with_spaces_and_equals():
    result = parse_eval_ratio("기술평가 : 가격평가 = 80 : 20")
    assert result.ratio.tech_percent == 80
    assert result.ratio.price_percent == 20


def test_ratio_form_swapped_order():
    result = parse_eval_ratio("가격:기술 = 20:80")
    assert result.ratio.tech_percent == 80
    assert result.ratio.price_percent == 20


def test_point_form():
    result = parse_eval_ratio("기술평가 90점, 가격평가 10점")
    assert result.ratio.tech_percent == 90
    assert result.ratio.price_percent == 10


def test_single_price_100_percent_fills_zero_tech():
    result = parse_eval_ratio("가격평가: 100%")
    assert result.ratio.tech_percent == 0
    assert result.ratio.price_percent == 100


def test_labelled_lines_with_percent_values():
    text = "기술평가 비율 : 80%\n가격평가 비율 : 20%"
    result = parse_eval_ratio(
        text,
        tech_labeled=LabeledRatio("80%", "기술평가 비율"),
        price_labeled=LabeledRatio("20%", "가격평가 비율"),
    )
    assert (result.ratio.tech_percent, result.ratio.price_percent) == (80, 20)


def test_labelled_lines_with_bare_numbers_default_to_percent():
    text = "기술평가 비율 : 80\n가격평가 비율 : 20"
    result = parse_eval_ratio(
        text,
        tech_labeled=LabeledRatio("80", "기술평가 비율"),
        price_labeled=LabeledRatio("20", "가격평가 비율"),
    )
    assert (result.ratio.tech_percent, result.ratio.price_percent) == (80, 20)


def test_labelled_points_are_taken_as_weight():
    text = "기술평가 점수 : 70점\n가격평가 점수 : 30점"
    result = parse_eval_ratio(
        text,
        tech_labeled=LabeledRatio("70점", "기술평가 점수"),
        price_labeled=LabeledRatio("30점", "가격평가 점수"),
    )
    assert (result.ratio.tech_percent, result.ratio.price_percent) == (70, 30)


def test_unusual_ratio_sum_is_normalized_and_flagged():
    result = parse_eval_ratio("기술:가격 = 6:3")
    assert result.scaled is True
    assert result.raw_sum == 9
    assert result.ratio.tech_percent == pytest.approx(66.67)
    assert result.ratio.price_percent == pytest.approx(33.33)


def test_decimal_percent_values():
    result = parse_eval_ratio("기술 66.5%, 가격 33.5%")
    assert result.ratio.tech_percent == 66.5
    assert result.ratio.price_percent == 33.5


def test_parser_reports_sum_warning():
    notice = _notice_with_ratio("기술 70%, 가격 20%\n")
    issues = {i.code: i for i in notice.issues}
    assert "EVAL_RATIO_SUM" in issues
    assert issues["EVAL_RATIO_SUM"].level == "warning"
    assert notice.eval_ratio.tech_percent == 70
    assert notice.eval_ratio.price_percent == 20


def test_parser_reports_incomplete_warning():
    notice = _notice_with_ratio("기술평가 80%\n")
    issues = {i.code for i in notice.issues}
    assert "EVAL_RATIO_INCOMPLETE" in issues
    assert notice.eval_ratio.tech_percent == 80
    assert notice.eval_ratio.price_percent is None


def test_parser_reports_missing_ratio_warning():
    notice = _notice_with_ratio("평가 기준은 별도 안내합니다.\n")
    assert "MISSING_EVAL_RATIO" in {i.code for i in notice.issues}
    assert notice.eval_ratio.tech_percent is None


def test_parser_reports_scaled_ratio_warning():
    notice = _notice_with_ratio("기술:가격 = 6:3\n")
    assert "EVAL_RATIO_SCALED" in {i.code for i in notice.issues}
    assert notice.eval_ratio.tech_percent == pytest.approx(66.67)


def test_ratio_word_inside_other_text_does_not_match():
    result = parse_eval_ratio("기술평가 자료는 회의 후 배포합니다")
    assert result.ratio is None
