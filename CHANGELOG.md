# Changelog

## 0.1.0 — 2026-12-21

First release.

- `kr-rfp-parse` CLI (`python -m kr_rfp_parser` also works): file or stdin in, JSON out, `--pretty`, `--strict`
- `parse_notice()` / `parse_notice_dict()` API
- Extractors: notice id, title, agency / demand agency, estimated price and base amount (with 110% derivation), technical/price evaluation ratio, licence codes, joint-supply and subcontracting status with the evidence sentence, deadline
- Validation issues with `error` / `warning` levels and stable codes
- 4 synthetic fixtures, pytest suite, and `benchmarks/run_benchmark.py`
