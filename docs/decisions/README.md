# Decision records

Short records of choices that shaped the parser: what was chosen, what was
rejected, and what follows from it. One file per decision, numbered in order.

| # | Status | Decision |
| --- | --- | --- |
| [0001](0001-rule-based-parser-before-llm.md) | live | Rule-based parsing first; a model is not in the extraction path |
| [0002](0002-null-with-issue-not-guess.md) | live | Missing or ambiguous fields stay null with a coded issue instead of a guess |
| [0003](0003-derived-amounts-110-percent.md) | live | Fill a missing amount with the 110% rule and record it in `derived_fields` |
| [0004](0004-evidence-for-rule-status.md) | live | Joint-supply/subcontracting is a 4-state value plus the evidence sentence |
| [0005](0005-plain-text-input-not-hwp.md) | live | Input is plain text; HWP/HWPX/PDF conversion happens upstream |
| [0006](0006-critical-checks-need-review-verdict.md) | live | Four disqualification-critical items return `O`/`X`/`?` with reasons and a source pointer |
