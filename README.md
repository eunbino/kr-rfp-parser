# kr-rfp-parser

[Korean](README.ko.md)

A rule-based parser for Korean public-procurement bid notices (KONEPS/G2B).
It pulls notice number, title, agencies, amounts, evaluation weights, licence
codes, joint-supply/subcontracting rules and the deadline out of plain notice
text and returns JSON. Regex and fixed rules only: no external API, no model,
no network. Same input, same JSON every time.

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

## Install

Python 3.10+. No runtime dependencies.

```bash
pip install .            # use
pip install -e ".[dev]"  # development (adds pytest)
```

## CLI

```bash
kr-rfp-parse parse notice.txt --pretty    # file
cat notice.txt | kr-rfp-parse parse -      # stdin
kr-rfp-parse parse notice.txt --strict     # exit 1 if any error-level issue
python -m kr_rfp_parser parse notice.txt   # module entry point
```

- Input is read as UTF-8 (BOM allowed); if that fails, it falls back to CP949.
- Exit codes: `0` ok, `1` error-level issue under `--strict`, `2` file/encoding/argument error.
- `kr-rfp-parser` is kept as an alias for the old script name.

Python API:

```python
from kr_rfp_parser import parse_notice, parse_notice_dict

notice = parse_notice(text)
for issue in notice.issues:
    print(issue.level, issue.code, issue.message)

data = parse_notice_dict(text)  # JSON-serialisable dict
```

## Output fields

| Field | Meaning |
| --- | --- |
| `notice_id` | Notice number (`R26BK01548732-01`, `20261221045-00`, `R26BK02011987`) |
| `title` | Notice title |
| `agency` / `demand_agency` | Issuing agency / end-user agency |
| `estimated_price_krw` | Estimated price in KRW, VAT excluded |
| `base_amount_krw` | Base amount in KRW, VAT included |
| `derived_fields` | Fields computed with the 110% rule when only one amount was present |
| `eval_ratio` | `tech_percent` / `price_percent` |
| `required_licenses` | 4-digit KONEPS licence code and name (`1468`, `소프트웨어사업자`) |
| `rules.joint_supply` | `allowed` / `not_allowed` / `restricted` / `unspecified` + evidence sentence |
| `rules.subcontracting` | Same 4-state + evidence sentence |
| `deadline` | ISO 8601, Asia/Seoul local time without offset |
| `issues` | Validation findings (`error` / `warning`, code, field, message) |

## Parsing rules

### Labels and values

The default shape is `label : value`. The following labels are also accepted
with a space and no colon: notice number, title, issuing agency, end-user
agency, estimated price, base amount, deadline lines, evaluation-weight lines.

A label on its own line takes the next non-empty line as its value.

```
공고 번호
  R26BK03112233-02
```

Full-width characters (`：`, `（`, `％`, full-width digits) are NFKC-normalised first.

### Amounts

- Supported: `180,000,000원`, `금 198,000,000 원 (부가가치세 포함)`, `1억 8천만원`, `1억 3,200만 원`, `1.5억원`, `2천5백만원`
- Parenthesised notes are ignored when computing the amount.
- Not supported: Korean numerals such as `일금 오억원정`, `백`/`십` units, negative values, sub-won amounts

If only the estimated price is present, `base_amount = estimated × 1.1`
(rounded to the won, ROUND_HALF_UP) and the field is listed in `derived_fields`.
If only the base amount is present, `estimated = base ÷ 1.1`. When both are
present and differ by more than 1 KRW, a `MONEY_INCONSISTENT` warning is emitted.

### Evaluation weights

Priority order:

1. Ratio notation: `기술:가격 = 7:3`, `기술평가 : 가격평가 = 80 : 20`, `가격:기술 = 20:80`
2. Labelled lines: `기술평가 비율 : 80%`, `가격평가 비율 : 20%`, `기술평가 점수 : 70점`
3. Percent notation: `기술 80%, 가격 20%`
4. Score notation: `기술평가 90점, 가격평가 10점`
5. A single `100%` fills the other side with 0 (`가격평가: 100%` → tech 0, price 100).

A ratio sum of 10 is multiplied by 10 (7:3 → 70/30); a sum of 100 is used as
is. Any other sum is rescaled to 100 with an `EVAL_RATIO_SCALED` warning.

### Licence codes

Reads `1468 소프트웨어사업자`, `1468(소프트웨어사업자)`, `소프트웨어사업자(1468)`,
and bare code lists such as `업종코드 : 0036, 0037`. A 4-digit number counts as
a code only when followed by an industry suffix (사업자, 공사업, 용역업,
설계업, 감리업, 제조업, 개발업, 서비스업, 업).

### Joint supply and subcontracting

The text is split into sentences; the first sentence containing the keyword
(공동수급, 공동도급, 컨소시엄 / 하도급) is classified:

1. Negation first: 불허, 금지, 불가, 허용하지 않, 허용되지 않, 참여할 수 없, 구성할 수 없 → `not_allowed`
2. Affirmation: 허용, 가능, 인정 → `allowed`
3. Limitation: 제한 → `restricted`
4. No decision sentence → `unspecified`

The sentence used is kept in `evidence`. If another sentence carries a
different classification, the first one wins and `RULE_CONFLICT` lists the rest.

### Deadline

Reads `2026. 12. 30. (수) 10:00`, `2027-01-08 17:00`, `2026/12/30 09:05`,
`2027년 1월 5일 오후 2시`, `2027년 1월 12일 오전 10시 30분`. If the weekday in
parentheses does not match the date, a `WEEKDAY_MISMATCH` warning is emitted.

Without a deadline label (or a value containing a date), the parser scans the
body for lines containing `입찰마감`, `제출 마감`, `마감일시`, `제출기한` and
similar. Lines with `공고마감`, `게시` or `개찰일시` are excluded.

## Validation issues

| Code | Level | Meaning |
| --- | --- | --- |
| `MISSING_NOTICE_ID` | error | Notice number not found |
| `INVALID_NOTICE_ID` | error | Label present but value could not be parsed |
| `MISSING_TITLE` | error | Title not found |
| `MISSING_PRICE` | error | Neither estimated price nor base amount found |
| `INVALID_AMOUNT` | error | Amount string could not be parsed |
| `MISSING_DEADLINE` | error | Deadline not found |
| `INVALID_DEADLINE` | error | Deadline label present but no date could be parsed |
| `MISSING_AGENCY` | warning | Issuing agency not found |
| `MONEY_INCONSISTENT` | warning | estimated × 1.1 differs from base by more than 1 KRW |
| `DEADLINE_TIME_MISSING` | warning | Deadline has no time of day |
| `WEEKDAY_MISMATCH` | warning | Stated weekday differs from the actual weekday |
| `MISSING_EVAL_RATIO` | warning | Evaluation weights not found |
| `EVAL_RATIO_INCOMPLETE` | warning | Only one of technical/price found |
| `EVAL_RATIO_SUM` | warning | Technical + price does not sum to 100% |
| `EVAL_RATIO_SCALED` | warning | Ratio sum was neither 10 nor 100 and was rescaled |
| `MISSING_LICENSES` | warning | No licence code found |
| `RULE_UNSPECIFIED` | warning | Could not classify joint supply / subcontracting |
| `RULE_CONFLICT` | warning | Several sentences give different classifications |

## Benchmark

Measured on the four synthetic fixtures (12 fields × 4 documents) against the
answers labeled by hand in `benchmarks/expected/`, next to a naive regex
baseline in `benchmarks/baseline.py`.

| extractor | field precision | field recall | exact docs | median ms/doc | p95 ms/doc |
| --- | ---: | ---: | ---: | ---: | ---: |
| kr-rfp-parser | 1.000 (46/46) | 1.000 (46/46) | 4/4 | 0.215 | 0.226 |
| naive regex baseline | 0.833 (25/30) | 0.543 (25/46) | 0/4 | 0.044 | 0.046 |

Python 3.12.16, Linux x86_64, 300 iterations. Reproduce with
`python benchmarks/run_benchmark.py`. Method and caveats are in
[`benchmarks/RESULTS.md`](benchmarks/RESULTS.md). Four synthetic fixtures — not
a claim about accuracy on real notices.

## Design notes

- No model on purpose: one notice parses in ~0.2 ms, needs no key, cost or
  network, and gives identical output for identical input, so regression tests
  can pin it down. The trade-off is that free-form text outside the known
  labels is missed.
- When only one amount is present, the 110% rule fills the other and records it
  in `derived_fields`, so computed values are not confused with stated ones.
- Joint-supply and subcontracting decisions keep the evidence sentence next to
  the status, so a wrong call can be checked against the source immediately.
- Longer rationale and rejected alternatives: [`docs/decisions/`](docs/decisions/).

## Out of scope

- Not an RFP proposal reader. It extracts fields from recurring labels and
  sentences in the notice itself.
- Does not open PDF, HWP or XLSX files; convert to text first.
- An amount without a label (`예산은 1억원이다`) stays empty.
- Licence codes are extracted literally as 4 digits plus name; they are not
  checked against the KONEPS licence master or statute.
- Public-holiday and business-day maths is out of scope.
- Agencies and notice numbers in `fixtures/` are synthetic examples.

## Development

```bash
pip install -e ".[dev]"
python -m pytest
```

Unit tests cover notice numbers, amounts, evaluation weights, dates, licence
codes, joint-supply/subcontracting rules, the fixture answers
(`tests/test_golden.py`) and the CLI. GitHub Actions runs tests and the
benchmark on Python 3.10–3.13 (`.github/workflows/ci.yml`).

MIT License · [Issues](https://github.com/eunbino/kr-rfp-parser/issues) · Contact: bidscope.kr@gmail.com
