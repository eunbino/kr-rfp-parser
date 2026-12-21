# 0002 — Missing or ambiguous fields stay null with a coded issue instead of a guess

- Status: live
- Date: 2026-12-21

## Context

A bid filter that silently fills a wrong price or a wrong joint-supply status
is worse than one that says "look at this". The parser also has to be usable
by a person scanning notices: an unknown should be visible, not averaged away.

## Decision

Every missing, unparseable or conflicting field is left `null` (or
`unspecified`) and reported in `issues` with a stable code, level (`error` /
`warning`), field and Korean message. `--strict` exits 1 when any `error`
issue exists. Callers can render an issue as "Needs Review (?)" without the
parser ever guessing.

## Rejected

- **Default values** (for example `tech_percent = 90` or
  `joint_supply = allowed`). They hide the ambiguity and look authoritative.
- **Silently skipping the field with no issue.** The JSON would be clean but
  the caller would not know what was not found.
- **One generic "parse error".** Codes like `MONEY_INCONSISTENT` or
  `RULE_CONFLICT` are what makes the output checkable and testable.

## Consequences

- The JSON has a `schema_version` (`1.0`) and a fixed issue-code table in the
  README; changing a code is a breaking change.
- `parse_notice(text).has_errors()` is the quick check for required fields.
