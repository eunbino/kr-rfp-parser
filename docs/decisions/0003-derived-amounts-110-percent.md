# 0003 — Fill a missing amount with the 110% rule and record it in `derived_fields`

- Status: live
- Date: 2026-12-21

## Context

Notices often state only one of the two amounts. In Korean public
procurement, the base amount (기초금액) is the estimated price (추정가격) plus
10% VAT, with rounding to the won. Some fixtures and real forms give only one
side.

## Decision

- If only `추정가격` is present: `base_amount_krw = round_half_up(estimate × 1.1)`.
- If only `기초금액` is present: `estimated_price_krw = round_half_up(base / 1.1)`.
- The computed field name is added to `derived_fields`.
- If both are present and differ by more than 1 KRW, emit a
  `MONEY_INCONSISTENT` warning and keep the stated values untouched.

## Rejected

- **Leaving the other amount null always.** Callers would have to re-implement
  the VAT rule (and its rounding) in every consuming tool.
- **Filling it silently.** A computed amount must not be mistaken for a value
  printed in the notice, so `derived_fields` makes the origin explicit.
- **`float` arithmetic.** ROUND_HALF_UP on integer won is exact with `Decimal`.

## Consequences

- Derived amounts are as reliable as the 110% rule; the unit tests cover the
  rounding boundary and the 1-KRW tolerance.
- A consumer that needs only stated values can ignore fields listed in
  `derived_fields`.
