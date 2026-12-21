# kr-rfp-parser

[English](README.en.md)

나라장터(KONEPS/G2B) 공고문 텍스트에서 공고번호, 공고명, 기관, 금액, 평가 비율, 업종코드, 공동수급·하도급 조건, 마감일시를 뽑아 JSON으로 바꾸는 규칙 기반 파서입니다. 정규식과 고정 규칙만 사용하고 외부 API·모델·네트워크를 호출하지 않으므로 같은 입력에는 항상 같은 JSON이 나옵니다.

```bash
pip install .
kr-rfp-parse parse fixtures/sample_software_bid.txt --pretty
```

```json
{
  "notice_id": "R26BK01548732-01",
  "title": "2027년 민원포털 통합 유지관리 용역",
  "agency": "한빛시청 정보통신과",
  "estimated_price_krw": 180000000,
  "base_amount_krw": 198000000,
  "eval_ratio": {"tech_percent": 80, "price_percent": 20},
  "required_licenses": [{"code": "1468", "name": "소프트웨어사업자"}],
  "deadline": "2026-12-30T10:00:00"
}
```

(전체 필드는 아래 표와 `benchmarks/expected/` 참고)

## 설치

Python 3.10 이상. 런타임 의존성은 없습니다.

```bash
pip install .            # 사용
pip install -e ".[dev]"  # 개발 (pytest 포함)
```

## CLI

```bash
kr-rfp-parse parse notice.txt --pretty    # 파일
cat notice.txt | kr-rfp-parse parse -      # 표준입력
kr-rfp-parse parse notice.txt --strict     # error 이슈가 있으면 종료 코드 1
python -m kr_rfp_parser parse notice.txt   # 모듈 실행
```

- 입력 파일은 UTF-8(BOM 포함)을 먼저 읽고, 실패하면 CP949로 읽습니다.
- 종료 코드: `0` 정상, `1` `--strict`에서 error 이슈 있음, `2` 파일·인코딩·인자 오류
- `kr-rfp-parser`는 예전 스크립트 이름으로 계속 동작합니다.

파이썬 API:

```python
from kr_rfp_parser import parse_notice, parse_notice_dict

notice = parse_notice(text)
for issue in notice.issues:
    print(issue.level, issue.code, issue.message)

data = parse_notice_dict(text)  # JSON 직렬화 가능한 dict
```

## 출력 필드

| JSON 필드 | 내용 |
| --- | --- |
| `notice_id` | 공고번호 (`R26BK01548732-01`, `20261221045-00`, `R26BK02011987` 형식) |
| `title` | 공고명 |
| `agency` / `demand_agency` | 발주·공고기관 / 수요기관 |
| `estimated_price_krw` | 추정가격 (원, 부가가치세 제외) |
| `base_amount_krw` | 기초금액 (원, 부가가치세 포함) |
| `derived_fields` | 한쪽 금액만 있을 때 110% 규칙으로 계산한 필드 목록 |
| `eval_ratio` | `tech_percent` / `price_percent` |
| `required_licenses` | 4자리 업종코드와 업종명 (`1468`, `소프트웨어사업자`) |
| `rules.joint_supply` | 공동수급: `allowed` / `not_allowed` / `restricted` / `unspecified` + 근거 문장 |
| `rules.subcontracting` | 하도급: 같은 4-state + 근거 문장 |
| `deadline` | 마감일시 ISO 8601 (Asia/Seoul 기준, 시간대 표기 없는 로컬 시각) |
| `issues` | 검증 결과 (`error` / `warning`, 코드, 필드, 메시지) |

## 파싱 규칙

### 라벨과 값

`항목 : 값` 형태를 기본으로 읽고, 아래 항목은 콜론 없이 공백으로 구분해도 읽습니다: 공고번호, 공고명, 발주기관, 수요기관, 추정가격, 기초금액, 마감일시 계열, 기술/가격평가 비율 계열.

라벨만 있는 줄은 다음 비어 있지 않은 줄을 값으로 봅니다.

```
공고 번호
  R26BK03112233-02
```

전각 문자(`：`, `（`, `％`, 전각 숫자)는 NFKC 정규화 후 처리합니다.

### 금액

- 지원: `180,000,000원`, `금 198,000,000 원 (부가가치세 포함)`, `1억 8천만원`, `1억 3,200만 원`, `1.5억원`, `2천5백만원`
- 괄호 안 주석은 금액 계산에서 제외합니다.
- 지원하지 않음: `일금 오억원정` 같은 한글 수사, `백`·`십` 단위, 음수, 원 단위 미만

추정가격만 있으면 `기초금액 = 추정가격 × 1.1`(원 단위 반올림, ROUND_HALF_UP)로 계산하고 `derived_fields`에 남깁니다. 기초금액만 있으면 `추정가격 = 기초금액 ÷ 1.1`로 계산합니다. 두 값이 모두 있을 때 1원을 넘게 어긋나면 `MONEY_INCONSISTENT` 경고를 냅니다.

### 평가 비율

인식 우선순위:

1. 비율 표기: `기술:가격 = 7:3`, `기술평가 : 가격평가 = 80 : 20`, `가격:기술 = 20:80`
2. 라벨 줄: `기술평가 비율 : 80%`, `가격평가 비율 : 20%`, `기술평가 점수 : 70점`
3. 퍼센트 표기: `기술 80%, 가격 20%`
4. 점수 표기: `기술평가 90점, 가격평가 10점`
5. 한쪽만 `100%`면 다른 쪽은 0으로 채웁니다(`가격평가: 100%` → 기술 0, 가격 100).

비율 표기의 합이 10이면 10배(7:3 → 70/30), 100이면 그대로 사용합니다. 그 밖의 합은 100으로 환산하고 `EVAL_RATIO_SCALED` 경고를 남깁니다.

### 업종코드

`1468 소프트웨어사업자`, `1468(소프트웨어사업자)`, `소프트웨어사업자(1468)`, `업종코드 : 0036, 0037`(이름 없는 코드 목록)을 읽습니다. 4자리 숫자 뒤에 업종 접미사(사업자, 공사업, 용역업, 설계업, 감리업, 제조업, 개발업, 서비스업, 업)가 붙은 경우만 코드로 봅니다.

### 공동수급·하도급

문장 단위로 나눈 뒤 키워드(공동수급, 공동도급, 컨소시엄 / 하도급)가 있는 문장의 표현을 봅니다.

1. 부정 표현 우선: 불허, 금지, 불가, 허용하지 않, 허용되지 않, 참여할 수 없, 구성할 수 없 → `not_allowed`
2. 긍정 표현: 허용, 가능, 인정 → `allowed`
3. 제한 표현: 제한 → `restricted`
4. 결정 문장이 없으면 `unspecified`

판별에 쓴 첫 문장을 `evidence`에 남깁니다. 서로 다른 판별이 나오는 문장이 함께 있으면 첫 판별을 채택하고 `RULE_CONFLICT` 경고에 나머지 문장을 적습니다.

### 마감일시

`2026. 12. 30. (수) 10:00`, `2027-01-08 17:00`, `2026/12/30 09:05`, `2027년 1월 5일 오후 2시`, `2027년 1월 12일 오전 10시 30분`을 읽습니다. 날짜 뒤 `(수)` 요일 표기가 실제 요일과 다르면 `WEEKDAY_MISMATCH` 경고를 냅니다.

마감일시 라벨이 없거나 값에 날짜가 없으면 본문에서 `입찰마감`, `제출 마감`, `마감일시`, `제출기한` 등이 있는 줄을 찾습니다. 이때 `공고마감`과 `게시`가 들어간 줄, `개찰일시` 줄은 제외합니다.

## 검증 이슈

| 코드 | 등급 | 의미 |
| --- | --- | --- |
| `MISSING_NOTICE_ID` | error | 공고번호를 찾지 못함 |
| `INVALID_NOTICE_ID` | error | 공고번호 라벨은 있으나 형식을 해석하지 못함 |
| `MISSING_TITLE` | error | 공고명을 찾지 못함 |
| `MISSING_PRICE` | error | 추정가격과 기초금액 모두 없음 |
| `INVALID_AMOUNT` | error | 금액 문자열을 해석하지 못함 |
| `MISSING_DEADLINE` | error | 마감일시를 찾지 못함 |
| `INVALID_DEADLINE` | error | 마감일시 라벨은 있으나 날짜로 해석하지 못함 |
| `MISSING_AGENCY` | warning | 발주기관을 찾지 못함 |
| `MONEY_INCONSISTENT` | warning | 추정가격 × 1.1과 기초금액이 1원 넘게 다름 |
| `DEADLINE_TIME_MISSING` | warning | 마감일에 시각이 없음 |
| `WEEKDAY_MISMATCH` | warning | 표기 요일과 실제 요일이 다름 |
| `MISSING_EVAL_RATIO` | warning | 평가 비율을 찾지 못함 |
| `EVAL_RATIO_INCOMPLETE` | warning | 기술/가격 한쪽 비율만 찾음 |
| `EVAL_RATIO_SUM` | warning | 기술+가격 합이 100%가 아님 |
| `EVAL_RATIO_SCALED` | warning | 비율 합이 10·100이 아니어서 환산함 |
| `MISSING_LICENSES` | warning | 업종코드를 찾지 못함 |
| `RULE_UNSPECIFIED` | warning | 공동수급/하도급 허용 여부를 판별하지 못함 |
| `RULE_CONFLICT` | warning | 서로 다른 판별 문장이 함께 있음 |

## Benchmark

`fixtures/`의 합성 공고 4건(12필드 × 4문서)을 손으로 라벨링한 정답(`benchmarks/expected/`)과 비교한 실측값입니다. naive 정규식 베이스라인(`benchmarks/baseline.py`)과 나란히 측정했습니다.

| extractor | field precision | field recall | exact docs | median ms/doc | p95 ms/doc |
| --- | ---: | ---: | ---: | ---: | ---: |
| kr-rfp-parser | 1.000 (46/46) | 1.000 (46/46) | 4/4 | 0.215 | 0.226 |
| naive regex baseline | 0.833 (25/30) | 0.543 (25/46) | 0/4 | 0.044 | 0.046 |

Python 3.12.16, Linux x86_64, 300회 반복. 재현: `python benchmarks/run_benchmark.py`. 측정 조건과 해석은 [`benchmarks/RESULTS.md`](benchmarks/RESULTS.md)에 적어 두었습니다. 합성 픽스처 4건 기준이라 일반 정확도 주장은 아닙니다.

## 설계 메모

- 모델을 쓰지 않았습니다. 공고 1건이 0.2ms 안에 끝나고 키·비용·네트워크가 필요 없으며, 같은 입력에 같은 출력이 나와야 회귀 테스트로 고정할 수 있기 때문입니다. 대신 라벨 밖의 자유 서술은 못 읽습니다.
- 금액이 한쪽만 있으면 `추정가격 × 1.1 = 기초금액` 규칙으로 계산하되, 계산한 필드를 `derived_fields`에 남겨 원문에 있던 값과 섞이지 않게 합니다.
- 공동수급·하도급은 불리언이 아니라 근거 문장(`evidence`)을 같이 남깁니다. 판정이 틀렸을 때 원문 문장에서 바로 확인할 수 있어야 합니다.
- 더 긴 이유와 버린 대안은 [`docs/decisions/`](docs/decisions/)에 기록해 두었습니다.

## 다루지 않는 것

- 첨부 RFP(제안요청서)의 과업 내용을 이해하는 도구가 아닙니다. 공고문에 반복되는 라벨과 문장에서 필드를 꺼내는 도구입니다.
- PDF, HWP, XLSX 파일은 직접 읽지 않습니다. 텍스트로 변환한 뒤 입력하세요.
- `예산은 1억원이다`처럼 라벨 없이 금액만 적히면 금액 필드는 비어 있습니다.
- 업종코드는 4자리 코드와 이름을 문자 그대로 추출하는 수준이며, 나라장터 업종 마스터나 법령과 대조하지 않습니다.
- 공휴일·영업일 계산은 범위 밖입니다.
- `fixtures/`의 기관명과 공고번호는 형식 확인을 위해 만든 가상 예시이며 실제 공고가 아닙니다.

## 개발

```bash
pip install -e ".[dev]"
python -m pytest
```

단위 테스트는 공고번호, 금액, 평가 비율, 날짜, 업종코드, 공동수급·하도급 규칙, 픽스처 4종의 정답 일치(`tests/test_golden.py`), CLI를 확인합니다. GitHub Actions(`.github/workflows/ci.yml`)에서 Python 3.10–3.13으로 테스트와 벤치마크를 실행합니다.

MIT License · [이슈](https://github.com/eunbino/kr-rfp-parser/issues) · 문의 bidscope.kr@gmail.com
