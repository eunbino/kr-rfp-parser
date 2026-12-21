# Benchmark — 2026-12-21

Reproduce with `python benchmarks/run_benchmark.py`. The script compares the
package against the naive regex baseline in `benchmarks/baseline.py` on the four
synthetic fixtures in `fixtures/`. Expected values are in
`benchmarks/expected/<fixture>.json`, labeled by hand from the fixture text.

| extractor | field precision | field recall | exact docs | median ms/doc | p95 ms/doc |
| --- | ---: | ---: | ---: | ---: | ---: |
| kr-rfp-parser | 1.000 (46/46) | 1.000 (46/46) | 4/4 | 0.215 | 0.226 |
| naive regex baseline | 0.833 (25/30) | 0.543 (25/46) | 0/4 | 0.044 | 0.046 |

- kr-rfp-parser 0.1.0
- Python 3.12.16, Linux 6.12.123-guest-1.2 (x86_64)
- 4 fixtures x 12 fields = 48 field slots; 46 hold a value, 2 expect `null`/`[]`
- 300 timing iterations after warm-up; median of per-document averages over the
  four fixtures, parsing only (file I/O excluded)

The baseline uses one regex per field: same-line `라벨: 값`, ASCII colons,
digit-only amounts, `%`-only evaluation ratios, the first 4-digit token for
licenses, keyword checks without sentence scope, and `YYYY.MM.DD HH:MM`
deadlines. It fails on Korean amounts (`1억 2천만 원`), Korean deadlines
(`2027년 1월 5일 오후 2시`), multi-line labels, full-width colons, derived
amounts, score-style ratios, `7:3` ratios and bulleted labels. It is also
about 5x faster, which is the whole trade: 0.04 ms versus 0.2 ms per notice.

The fixture set is small and synthetic. These numbers show that the parser
covers the format variants the fixtures exercise; they are not a claim about
accuracy on real KONEPS notices.
