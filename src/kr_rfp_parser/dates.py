"""Korean date/time parsing for bid submission deadlines."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime

WEEKDAY_CHARS = "월화수목금토일"

_KO_DATE_RE = re.compile(r"(\d{4})\s*년\s*(\d{1,2})\s*월\s*(\d{1,2})\s*일")
_KO_HMS_RE = re.compile(r"(\d{1,2})\s*시\s*(\d{1,2})\s*분")
_KO_HOUR_RE = re.compile(r"(\d{1,2})\s*시")

_DATE_TIME_RE = re.compile(
    r"(?P<year>\d{4})\s*(?P<sep>[.\-/])\s*(?P<month>\d{1,2})\s*(?P=sep)\s*(?P<day>\d{1,2})\.?"
    r"(?:\s*\((?P<weekday>[월화수목금토일])\))?"
    r"(?:\s*(?P<ampm>오전|오후))?"
    r"(?:\s*(?P<hour>\d{1,2})\s*:\s*(?P<minute>\d{1,2}))?"
)


@dataclass(frozen=True)
class ParsedDeadline:
    """A parsed deadline. The datetime is naive local time (Asia/Seoul)."""

    value: datetime
    has_time: bool
    annotated_weekday: str | None
    raw: str

    @property
    def weekday_matches(self) -> bool | None:
        if self.annotated_weekday is None:
            return None
        return self.annotated_weekday == WEEKDAY_CHARS[self.value.weekday()]

    def to_iso(self) -> str:
        if self.has_time:
            return self.value.isoformat(timespec="seconds")
        return self.value.date().isoformat()


def _prepare(text: str) -> str:
    """Rewrite Korean date/time words into the numeric form."""
    text = _KO_DATE_RE.sub(lambda m: f"{m.group(1)}.{m.group(2)}.{m.group(3)}.", text)
    text = _KO_HMS_RE.sub(lambda m: f"{int(m.group(1))}:{int(m.group(2)):02d}", text)
    text = _KO_HOUR_RE.sub(lambda m: f"{int(m.group(1))}:00", text)
    return text


def parse_deadline(text: str) -> ParsedDeadline | None:
    """Return the first valid date/time in ``text``, or None.

    Returns None when no date is found or when the date/time values are out
    of range (for example 2026-02-30 or 25:10).
    """
    if not text:
        return None
    prepared = _prepare(text)
    for match in _DATE_TIME_RE.finditer(prepared):
        year = int(match.group("year"))
        month = int(match.group("month"))
        day = int(match.group("day"))
        hour_s = match.group("hour")
        minute_s = match.group("minute")
        ampm = match.group("ampm")

        has_time = hour_s is not None
        hour = int(hour_s) if hour_s is not None else 0
        minute = int(minute_s) if minute_s is not None else 0

        if ampm is not None:
            if hour > 12 or hour == 0:
                return None
            if ampm == "오후" and hour < 12:
                hour += 12
            elif ampm == "오전" and hour == 12:
                hour = 0

        if not (0 <= hour <= 23 and 0 <= minute <= 59):
            return None
        try:
            value = datetime(year, month, day, hour, minute)
        except ValueError:
            return None

        return ParsedDeadline(
            value=value,
            has_time=has_time,
            annotated_weekday=match.group("weekday"),
            raw=match.group(0).strip(),
        )
    return None
