# 0006 — Disqualification-critical items get an explicit `?` (needs review) verdict with a source pointer

- Status: live
- Date: 2026-12-22

## Context

A stress test on 20 real G2B service notices (HWP/HWPX/PDF attachment bundles,
2,523 pages) showed that the four items deciding disqualification —
participation licence code, joint supply, performance scope and the evaluation
criteria table — are exactly where the text is least trustworthy. HWP/HWPX
conversion flattens tables row by row, a bundle mixes the notice and the RFP,
and joint-supply sentences are qualified by mode ("분담이행방식은 불허").
On the 20 notices the previous parser stated definite answers that were wrong
for joint supply in 4 cases, and had no field at all for performance scope or
table structure.

## Decision

Add `critical_checks` (schema 1.1): one entry per item with
`verdict` `O` / `X` / `?`. When confidence is low the verdict is `?`, never a
definite `O`/`X`, and it always carries `reasons` and a `source` location
(`page` from form-feed breaks, 1-based `line`, nearest heading `section`,
160-character `snippet`). Each `?` also emits a `REVIEW_*` warning in `issues`.
A flattened scoring table can never become `O`; recovered item/weight pairs
are kept in `details.recovered_rows` for context only.

## Rejected

- **Force a best guess and let the UI flag it.** The JSON is what downstream
  filters read; a definite value gets used.
- **Return only `null` with an issue.** The four items differ in kind and a
  caller needs the reason, the location and the provisional value together.
- **Recover the table and call it `O` when the weights sum to 100.** Pairing a
  label with a weight across flattened lines is a guess even when the total is
  plausible.
- **Only support one page marker format.** `\f` is the one form-feed character
  every text converter can emit; without it `page` stays `null` and line,
  section and snippet still locate the evidence.

## Consequences

- `schema_version` is `1.1`; `critical_checks` and `needs_review` are additive.
- Real bundles are expected to produce many `?` verdicts until table structure
  is preserved upstream (`rhwp export-tables` is the next step).
- Tests pin the `?` behavior on flattened tables, qualified negations,
  conflicting periods and false-positive phrases (`tests/test_critical.py`).
