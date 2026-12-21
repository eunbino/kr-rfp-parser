# 0001 — Rule-based parsing first; a model is not in the extraction path

- Status: live
- Date: 2026-12-21

## Context

Bid notices repeat the same labels and sentence shapes from notice to notice:
notice number, title, agencies, amounts, evaluation weights, licence codes,
joint-supply/subcontracting wording, deadline. Most of the work is absorbing
the format variants (`180,000,000원` vs `1억 8천만 원`, `기술:가격 = 7:3` vs
two labelled lines, `2026. 12. 30. (수) 10:00` vs `2027년 1월 5일 오후 2시`).

## Decision

Use regex and fixed rules only. No API key, no network call, no model call in
`parse_notice()`.

## Rejected

- **LLM extraction for every notice.** Non-deterministic output cannot be
  pinned by tests, adds per-notice cost and a key, and makes failures hard to
  reproduce. It also gives no sentence-level evidence without extra prompting.
- **Hybrid (LLM fallback inside the parser).** The parser's contract is "same
  input, same JSON". A hidden fallback breaks that contract; callers who want
  a fallback can run it on fields that came back null with an issue.

## Consequences

- One notice parses in ~0.2 ms (see `benchmarks/RESULTS.md`), offline.
- Tests can assert exact output; `tests/test_golden.py` pins four fixtures.
- Free-form text outside the known labels is missed. That is the documented
  boundary, not a bug.
- When the pattern set needs to grow, add a fixture and a rule; the change is
  reviewable as a diff.
