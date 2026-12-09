"""Tithi lookups and observance-day rules.

Pure Python with no Home Assistant imports, so it can be unit tested on its own.

Terms used here:
  span       - one occurrence of a tithi, from its start instant to the next tithi's start.
  udaya      - the tithi active at local sunrise; it normally names the day.
  kshaya     - a span that contains no sunrise, so no day would be named after it.
  vriddhi    - a span that contains two sunrises, so two days would be named after it.
  observance - the single local date (normally) on which a span is observed.
"""

from __future__ import annotations

import bisect
import json
from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone, tzinfo
from enum import StrEnum
from functools import lru_cache
from pathlib import Path

TITHI_NAMES: dict[int, str] = {
    1: "Shukla Pratipada",
    2: "Shukla Dvitiya",
    3: "Shukla Tritiya",
    4: "Shukla Chaturthi",
    5: "Shukla Panchami",
    6: "Shukla Shashthi",
    7: "Shukla Saptami",
    8: "Shukla Ashtami",
    9: "Shukla Navami",
    10: "Shukla Dasami",
    11: "Shukla Ekadasi",
    12: "Shukla Dwadasi",
    13: "Shukla Trayodasi",
    14: "Shukla Chaturdashi",
    15: "Purnima",
    16: "Krishna Pratipada",
    17: "Krishna Dvitiya",
    18: "Krishna Tritiya",
    19: "Krishna Chaturthi",
    20: "Krishna Panchami",
    21: "Krishna Shashthi",
    22: "Krishna Saptami",
    23: "Krishna Ashtami",
    24: "Krishna Navami",
    25: "Krishna Dasami",
    26: "Krishna Ekadasi",
    27: "Krishna Dwadasi",
    28: "Krishna Trayodasi",
    29: "Krishna Chaturdashi",
    30: "Amavasya",
}

# A tithi lasts at most ~27 h, so a span touches at most 3 local dates; this margin
# is enough to find every span that could be observed on a given date.
_SEARCH_MARGIN = timedelta(days=3)


class DataRangeError(LookupError):
    """Raised when a moment is outside the bundled tithi data."""


class KshayaRule(StrEnum):
    """Which day observes a tithi that is present at no sunrise."""

    MOST_OF_DAY = "most_of_day"
    START_DAY = "start_day"
    END_DAY = "end_day"
    SKIP = "skip"


class VriddhiRule(StrEnum):
    """Which day observes a tithi that is present at two sunrises."""

    MOST_OF_DAY = "most_of_day"
    FIRST_DAY = "first_day"
    SECOND_DAY = "second_day"
    BOTH_DAYS = "both_days"


class DayMeasure(StrEnum):
    """What "most of the day" is measured against."""

    CIVIL = "civil"  # local midnight to midnight
    DAYLIGHT = "daylight"  # local sunrise to sunset


class ObservanceKind(StrEnum):
    """How the observance day was chosen."""

    UDAYA = "udaya"
    KSHAYA = "kshaya"
    VRIDDHI = "vriddhi"


@dataclass(frozen=True)
class ObservanceRules:
    kshaya: KshayaRule = KshayaRule.MOST_OF_DAY
    vriddhi: VriddhiRule = VriddhiRule.MOST_OF_DAY
    measure: DayMeasure = DayMeasure.CIVIL


def tithi_name(number: int) -> str:
    return TITHI_NAMES[number]


def paksha(number: int) -> str:
    return "Shukla" if number <= 15 else "Krishna"


def paksha_tithi(number: int) -> int:
    """Number within the paksha, 1-15 (Purnima and Amavasya are both 15)."""
    return (number - 1) % 15 + 1


@dataclass(frozen=True)
class TithiSpan:
    number: int  # 1-30
    start: datetime  # UTC, aware
    end: datetime  # UTC, aware (exclusive)

    @property
    def name(self) -> str:
        return TITHI_NAMES[self.number]

    @property
    def paksha(self) -> str:
        return paksha(self.number)

    @property
    def paksha_tithi(self) -> int:
        return paksha_tithi(self.number)

    def contains(self, moment: datetime) -> bool:
        return self.start <= moment < self.end


@dataclass(frozen=True)
class Observance:
    day: date
    span: TithiSpan
    kind: ObservanceKind


class TithiTable:
    """Consecutive tithi start instants loaded from the bundled data file."""

    def __init__(self, first_tithi: int, starts: list[int]) -> None:
        if len(starts) < 2:
            raise ValueError("Need at least two tithi start times")
        if not 1 <= first_tithi <= 30:
            raise ValueError(f"first_tithi out of range: {first_tithi}")
        self._first = first_tithi
        self._starts = starts

    @classmethod
    def from_file(cls, path: str | Path) -> TithiTable:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        return cls(data["first_tithi"], data["starts"])

    @property
    def valid_from(self) -> datetime:
        return _utc(self._starts[0])

    @property
    def valid_until(self) -> datetime:
        """End of the last complete span."""
        return _utc(self._starts[-1])

    def __len__(self) -> int:
        return len(self._starts) - 1  # number of complete spans

    def span(self, index: int) -> TithiSpan:
        if not 0 <= index < len(self):
            raise DataRangeError(f"Span index {index} outside data")
        return TithiSpan(
            number=(self._first - 1 + index) % 30 + 1,
            start=_utc(self._starts[index]),
            end=_utc(self._starts[index + 1]),
        )

    def index_at(self, moment: datetime) -> int:
        index = bisect.bisect_right(self._starts, moment.timestamp()) - 1
        if not 0 <= index < len(self):
            raise DataRangeError(
                f"{moment.isoformat()} is outside the tithi data "
                f"({self.valid_from.isoformat()} to {self.valid_until.isoformat()})"
            )
        return index

    def at(self, moment: datetime) -> TithiSpan:
        """The tithi active at an aware datetime."""
        return self.span(self.index_at(moment))

    def spans(self, start: datetime, end: datetime) -> Iterator[TithiSpan]:
        """Spans overlapping [start, end), clipped to the available data."""
        first = max(bisect.bisect_right(self._starts, start.timestamp()) - 1, 0)
        last = bisect.bisect_left(self._starts, end.timestamp())  # first start >= end
        for index in range(first, min(last, len(self))):
            yield self.span(index)


SunFunction = Callable[[date], datetime | None]
"""Returns the aware sunrise (or sunset) for a local date, or None if there is none."""


class TithiCalendar:
    """Answers tithi questions for one location and one set of observance rules."""

    def __init__(
        self,
        table: TithiTable,
        tz: tzinfo,
        sunrise: SunFunction,
        sunset: SunFunction,
        rules: ObservanceRules | None = None,
    ) -> None:
        self.table = table
        self.tz = tz
        self.rules = rules or ObservanceRules()
        self._sunrise = lru_cache(maxsize=4096)(sunrise)
        self._sunset = lru_cache(maxsize=4096)(sunset)

    # --- basic lookups ---------------------------------------------------

    def current(self, moment: datetime) -> TithiSpan:
        return self.table.at(moment)

    def sunrise(self, day: date) -> datetime | None:
        return self._sunrise(day)

    def sunset(self, day: date) -> datetime | None:
        return self._sunset(day)

    def midnight(self, day: date) -> datetime:
        return datetime.combine(day, time(), tzinfo=self.tz)

    def local_date(self, moment: datetime) -> date:
        return moment.astimezone(self.tz).date()

    def udaya(self, day: date) -> TithiSpan:
        """Tithi at local sunrise (local 06:00 where the sun does not rise)."""
        rise = self.sunrise(day) or datetime.combine(day, time(6), tzinfo=self.tz)
        return self.table.at(rise)

    def sunrise_days(self, span: TithiSpan) -> list[date]:
        """Local dates whose sunrise falls inside the span."""
        days = []
        for day in _date_range(
            self.local_date(span.start) - timedelta(days=1),
            self.local_date(span.end) + timedelta(days=1),
        ):
            rise = self.sunrise(day)
            if rise is not None and span.contains(rise):
                days.append(day)
        return days

    # --- observance rules ------------------------------------------------

    def observances_of(self, span: TithiSpan) -> list[Observance]:
        """The day(s) on which this occurrence of the tithi is observed."""
        days = self.sunrise_days(span)
        rules = self.rules

        if len(days) == 1:
            return [Observance(days[0], span, ObservanceKind.UDAYA)]

        if not days:
            kind = ObservanceKind.KSHAYA
            if rules.kshaya is KshayaRule.SKIP:
                chosen: list[date] = []
            elif rules.kshaya is KshayaRule.START_DAY:
                chosen = [self.local_date(span.start)]
            elif rules.kshaya is KshayaRule.END_DAY:
                chosen = [self.local_date(span.end - timedelta(microseconds=1))]
            else:
                candidates = list(
                    _date_range(
                        self.local_date(span.start),
                        self.local_date(span.end - timedelta(microseconds=1)),
                    )
                )
                chosen = [self._most_covered(span, candidates)]
        else:
            # Two sunrises (a span is too short for three).
            kind = ObservanceKind.VRIDDHI
            if rules.vriddhi is VriddhiRule.FIRST_DAY:
                chosen = [days[0]]
            elif rules.vriddhi is VriddhiRule.SECOND_DAY:
                chosen = [days[-1]]
            elif rules.vriddhi is VriddhiRule.BOTH_DAYS:
                chosen = days
            else:
                chosen = [self._most_covered(span, days)]

        return [Observance(day, span, kind) for day in chosen]

    def observances(
        self, first_day: date, last_day: date, tithis: Iterable[int] | None = None
    ) -> list[Observance]:
        """Observances with first_day <= day <= last_day, sorted by day."""
        wanted = set(tithis) if tithis is not None else None
        result = []
        for span in self.table.spans(
            self.midnight(first_day) - _SEARCH_MARGIN,
            self.midnight(last_day + timedelta(days=1)) + _SEARCH_MARGIN,
        ):
            if wanted is not None and span.number not in wanted:
                continue
            result.extend(
                obs for obs in self.observances_of(span) if first_day <= obs.day <= last_day
            )
        result.sort(key=lambda obs: (obs.day, obs.span.start))
        return result

    def observance_on(self, number: int, day: date) -> Observance | None:
        """The observance of tithi `number` on `day`, if there is one."""
        found = self.observances(day, day, [number])
        return found[0] if found else None

    def next_observance(self, number: int, from_day: date) -> Observance | None:
        """The first observance of tithi `number` on or after from_day."""
        try:
            index = self.table.index_at(self.midnight(from_day) - _SEARCH_MARGIN)
        except DataRangeError:
            index = 0
        for i in range(index, len(self.table)):
            span = self.table.span(i)
            if span.number != number:
                continue
            for obs in self.observances_of(span):
                if obs.day >= from_day:
                    return obs
        return None

    # --- helpers ---------------------------------------------------------

    def _most_covered(self, span: TithiSpan, candidates: list[date]) -> date:
        """The candidate day the span overlaps most; ties go to the earlier day."""
        if self.rules.measure is DayMeasure.DAYLIGHT:
            cover = [self._overlap(span, *self._daylight(day)) for day in candidates]
            if any(cover):
                return candidates[cover.index(max(cover))]
            # Entirely at night: fall back to the whole day.
        cover = [
            self._overlap(span, self.midnight(day), self.midnight(day + timedelta(days=1)))
            for day in candidates
        ]
        return candidates[cover.index(max(cover))]

    def _daylight(self, day: date) -> tuple[datetime, datetime]:
        rise, set_ = self.sunrise(day), self.sunset(day)
        if rise is None or set_ is None:
            return self.midnight(day), self.midnight(day + timedelta(days=1))
        return rise, set_

    @staticmethod
    def _overlap(span: TithiSpan, start: datetime, end: datetime) -> float:
        return max((min(span.end, end) - max(span.start, start)).total_seconds(), 0.0)


def _utc(timestamp: int) -> datetime:
    return datetime.fromtimestamp(timestamp, timezone.utc)


def _date_range(first: date, last: date) -> Iterator[date]:
    day = first
    while day <= last:
        yield day
        day += timedelta(days=1)
