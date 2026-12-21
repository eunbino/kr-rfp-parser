# 0005 — Input is plain text; HWP/HWPX/PDF conversion happens upstream

- Status: live
- Date: 2026-12-21

## Context

Korean notices and RFPs circulate as `.hwp` (HWP 5.0 binary container),
`.hwpx` (zipped OWPML XML) and `.pdf`. Their tables do not become line-ordered
text on extraction: cell order, merged cells and page breaks change which
label sits next to which value. Converting them well is its own problem
(encoding, embedded tables, scanned PDFs).

## Decision

`kr-rfp-parser` takes UTF-8/CP949 plain text (file or stdin) and nothing else.
Conversion from HWP/HWPX/PDF is out of scope; the README says to convert to
text first.

## Rejected

- **Bundling an HWP extractor.** Binary OLE parsing plus table reconstruction
  would dominate the dependency footprint and the bug surface, and the output
  would still vary by document layout.
- **Reading table cells by cell index.** The label/value association depends
  on the layout; a wrong guess would feed the parser garbage with no issue
  raised.

## Consequences

- Zero runtime dependencies and a small, testable surface.
- Layout-heavy attachments (proposal documents with tables) remain a human or
  upstream-extraction job; the parser's rules target notices whose labels and
  values survive plain-text conversion.
- If a real converter is added later, it belongs outside the extraction path
  and its output should still be pinned by fixtures.
