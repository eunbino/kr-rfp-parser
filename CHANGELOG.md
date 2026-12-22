# Changelog

## 0.2.0 — schema 1.1 — 2026-12-22

Field test on 20 real G2B service notices with HWP/HWPX/PDF attachment bundles
showed that flattened tables and cross-document wording make definite O/X
answers unsafe for the four items that decide disqualification.

### Added — critical checks

- `critical_checks` in the output: one entry per item (`participation_license`,
  `joint_supply`, `performance_scope`, `evaluation_table`) with
  `verdict` `O` / `X` / `?`, `summary`, `reasons`, `source` and `details`.
- `needs_review` at the top level is `true` when any check is `?`.
- Every `?` carries at least one reason and a source location: `page` (when the
  text uses form-feed page breaks), 1-based `line`, nearest heading `section`
  and `snippet` (up to 160 characters).
- `?` verdicts also add `REVIEW_PARTICIPATION_LICENSE`, `REVIEW_JOINT_SUPPLY`,
  `REVIEW_PERFORMANCE_SCOPE` or `REVIEW_EVALUATION_TABLE` warnings to `issues`.

### Added — source tracking helpers

- `split_sentences_with_offsets()` keeps sentence character offsets.
- `RuleParse.decisions` exposes each deciding sentence with its offset.
- `LicenseHit` / `extract_license_hits()` expose code position and match kind
  (`code_first`, `name_first`, `labeled`, `paren`, `bare`).
- Labelled codes (`업종코드: 1468`), parenthetical code lists
  (`소프트웨어 사업자(컴퓨터 관련 서비스사업, 1468)`) and names split across a
  line break are resolved; year-like bare numbers (`2026학년도`) are ignored.

### Fixed — rule phrase false positives

- `인정` inside `개인정보` no longer counts as an allowance phrase.
- `실적 … 인정` scoring clauses are not taken as joint-supply decisions.
- `불가피` and `허용안내` are no longer read as prohibitions.

### Compatibility

- New JSON fields are additive; `schema_version` moved from `1.0` to `1.1`.

## 0.1.0 — 2026-12-21

First release.

- `kr-rfp-parse` CLI (`python -m kr_rfp_parser` also works): file or stdin in, JSON out, `--pretty`, `--strict`
- `parse_notice()` / `parse_notice_dict()` API
- Extractors: notice id, title, agency / demand agency, estimated price and base amount (with 110% derivation), technical/price evaluation ratio, licence codes, joint-supply and subcontracting status with the evidence sentence, deadline
- Validation issues with `error` / `warning` levels and stable codes
- 4 synthetic fixtures, pytest suite, and `benchmarks/run_benchmark.py`
