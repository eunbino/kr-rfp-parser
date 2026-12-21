# 0004 — Joint-supply/subcontracting is a 4-state value plus the evidence sentence

- Status: live
- Date: 2026-12-21

## Context

Wording varies: `공동수급체 구성은 불허합니다`, `컨소시엄 허용`,
`하도급 금지`, `해당 없음`. A bare boolean loses the difference between
"not allowed" and "not mentioned", and gives a reader no way to check a
disputed result.

## Decision

Classify to `allowed`, `not_allowed`, `restricted` or `unspecified`, and keep
the sentence that decided it in `evidence`. Negation (`불허`, `금지`, `불가`,
`허용하지 않`, …) beats affirmation (`허용`, `가능`, `인정`). Sentences are
split first so a `하도급 불허` sentence cannot be read as allowing anything.
When two sentences disagree, the first classification wins and `RULE_CONFLICT`
lists the rest.

## Rejected

- **Boolean `allowed`.** "Unspecified" and "restricted" would be flattened.
- **Whole-document keyword search.** `불허` in one paragraph and `허용` in a
  boilerplate footer would collide; sentence scope avoids that.
- **First match only, no conflict warning.** A conflicting sentence is exactly
  what a human reviewer needs to see.

## Consequences

- Output is larger (one sentence string per rule), but a wrong call can be
  checked against the notice in seconds.
- Fixture answers in `benchmarks/expected/` compare the status; evidence is
  not scored.
