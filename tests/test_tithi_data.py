"""Tests for tithi_data, cross-checked against hindu_lunar_calender.db where available."""

from __future__ import annotations

import sqlite3
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

from tithi_data import (
    DataRangeError,
    DayMeasure,
    KshayaRule,
    ObservanceKind,
    ObservanceRules,
    TithiCalendar,
    TithiTable,
    VriddhiRule,
)

ROOT = Path(__file__).resolve().parent.parent
DATA_FILE = ROOT / "custom_components" / "hindu_tithi" / "data" / "tithis.json"
DB_FILE = ROOT / "hindu_lunar_calender.db"
IST = ZoneInfo("Asia/Kolkata")
AMAVASYA, SHUKLA_DWADASI = 30, 12


@pytest.fixture(scope="session")
def table() -> TithiTable:
    return TithiTable.from_file(DATA_FILE)


@pytest.fixture(scope="session")
def tirupati_sun() -> tuple[dict[date, datetime], dict[date, datetime]]:
    """Sunrise/sunset per date from the suntithi table (IST strings)."""
    if not DB_FILE.exists():
        pytest.skip("hindu_lunar_calender.db not present")
    rises, sets = {}, {}
    with sqlite3.connect(DB_FILE) as conn:
        for rise, set_ in conn.execute("SELECT risedate, setdate FROM suntithi"):
            r = datetime.strptime(rise, "%Y-%m-%d %H:%M:%S.%f").replace(tzinfo=IST)
            s = datetime.strptime(set_, "%Y-%m-%d %H:%M:%S.%f").replace(tzinfo=IST)
            rises[r.date()] = r
            sets[r.date()] = s
    return rises, sets


def tirupati(table, tirupati_sun, **rules) -> TithiCalendar:
    rises, sets = tirupati_sun
    return TithiCalendar(table, IST, rises.get, sets.get, ObservanceRules(**rules))


def ist(text: str) -> datetime:
    return datetime.fromisoformat(text).replace(tzinfo=IST)


# --- TithiTable ------------------------------------------------------------


def test_spans_are_contiguous_and_sequential(table):
    previous = table.span(0)
    for i in range(1, len(table)):
        span = table.span(i)
        assert span.start == previous.end
        assert span.number == previous.number % 30 + 1
        assert timedelta(hours=19) < span.end - span.start < timedelta(hours=27)
        previous = span


def test_at_returns_span_containing_moment(table):
    # From the DB: Krishna Navami starts 2026-12-01 23:14:21 IST.
    start = ist("2026-12-01 23:14:22")
    assert table.at(start).name == "Krishna Navami"
    assert table.at(start - timedelta(seconds=2)).name == "Krishna Ashtami"
    span = table.at(start)
    assert span.contains(start) and span.paksha == "Krishna" and span.paksha_tithi == 9


def test_outside_data_raises(table):
    with pytest.raises(DataRangeError):
        table.at(datetime(2020, 1, 1, tzinfo=timezone.utc))
    with pytest.raises(DataRangeError):
        table.at(datetime(2045, 1, 1, tzinfo=timezone.utc))


def test_spans_in_range_overlap_range(table):
    start, end = ist("2026-12-01 00:00"), ist("2026-12-08 00:00")
    spans = list(table.spans(start, end))
    assert spans[0].start <= start < spans[0].end
    assert spans[-1].start < end <= spans[-1].end
    assert len(spans) in (7, 8, 9)


# --- Udaya tithi ------------------------------------------------------------


def test_udaya_matches_db_for_every_day(table, tirupati_sun):
    cal = tirupati(table, tirupati_sun)
    with sqlite3.connect(DB_FILE) as conn:
        rows = conn.execute("SELECT risedate, tithi FROM suntithi").fetchall()
    mismatches = []
    for rise, expected in rows:
        day = datetime.strptime(rise, "%Y-%m-%d %H:%M:%S.%f").date()
        if cal.udaya(day).number != expected:
            mismatches.append((day, expected, cal.udaya(day).number))
    assert not mismatches, mismatches[:10]
    assert len(rows) > 6000


# --- Observance rules (real cases from Tirupati data) -------------------------

# Amavasya 2024-02-09 08:02 -> 2024-02-10 04:29 IST: no sunrise (kshaya).
KSHAYA_DAY = date(2024, 2, 9)
# Amavasya 2023-09-14 04:49 -> 2023-09-15 07:09 IST: two sunrises (vriddhi).
VRIDDHI_DAY = date(2023, 9, 14)


def test_kshaya_amavasya_rules(table, tirupati_sun):
    span = table.at(ist("2024-02-09 12:00"))
    assert span.number == AMAVASYA

    def days(rule):
        cal = tirupati(table, tirupati_sun, kshaya=rule)
        observed = cal.observances_of(span)
        assert all(o.kind is ObservanceKind.KSHAYA for o in observed)
        return [o.day for o in observed]

    assert days(KshayaRule.MOST_OF_DAY) == [KSHAYA_DAY]  # 16 h vs 4.5 h
    assert days(KshayaRule.START_DAY) == [KSHAYA_DAY]
    assert days(KshayaRule.END_DAY) == [KSHAYA_DAY + timedelta(days=1)]
    assert days(KshayaRule.SKIP) == []


def test_vriddhi_amavasya_rules(table, tirupati_sun):
    span = table.at(ist("2023-09-14 12:00"))
    assert span.number == AMAVASYA
    nxt = VRIDDHI_DAY + timedelta(days=1)

    def days(rule):
        cal = tirupati(table, tirupati_sun, vriddhi=rule)
        observed = cal.observances_of(span)
        assert all(o.kind is ObservanceKind.VRIDDHI for o in observed)
        return [o.day for o in observed]

    assert days(VriddhiRule.MOST_OF_DAY) == [VRIDDHI_DAY]
    assert days(VriddhiRule.FIRST_DAY) == [VRIDDHI_DAY]
    assert days(VriddhiRule.SECOND_DAY) == [nxt]
    assert days(VriddhiRule.BOTH_DAYS) == [VRIDDHI_DAY, nxt]


def test_observance_on_and_next(table, tirupati_sun):
    cal = tirupati(table, tirupati_sun)
    assert cal.observance_on(AMAVASYA, KSHAYA_DAY).kind is ObservanceKind.KSHAYA
    assert cal.observance_on(AMAVASYA, KSHAYA_DAY + timedelta(days=1)) is None
    assert cal.next_observance(AMAVASYA, KSHAYA_DAY - timedelta(days=10)).day == KSHAYA_DAY
    nxt = cal.next_observance(AMAVASYA, KSHAYA_DAY + timedelta(days=1))
    assert 27 <= (nxt.day - KSHAYA_DAY).days <= 31


@pytest.mark.parametrize("measure", list(DayMeasure))
def test_default_rules_give_exactly_one_day_per_occurrence(table, tirupati_sun, measure):
    cal = tirupati(table, tirupati_sun, measure=measure)
    rises = tirupati_sun[0]
    first, last = min(rises) + timedelta(days=3), max(rises) - timedelta(days=3)
    for number in (AMAVASYA, SHUKLA_DWADASI):
        spans = [
            s
            for s in table.spans(cal.midnight(first), cal.midnight(last))
            if s.number == number and cal.midnight(first) < s.start and s.end < cal.midnight(last)
        ]
        days = []
        for span in spans:
            observed = cal.observances_of(span)
            assert len(observed) == 1, span
            days.append(observed[0].day)
        gaps = [(b - a).days for a, b in zip(days, days[1:])]
        assert min(gaps) >= 27 and max(gaps) <= 32, (number, min(gaps), max(gaps))
        assert len(days) > 200


def test_observances_range_query(table, tirupati_sun):
    cal = tirupati(table, tirupati_sun)
    found = cal.observances(date(2024, 1, 1), date(2024, 12, 31), [AMAVASYA, SHUKLA_DWADASI])
    assert sum(o.span.number == AMAVASYA for o in found) in (12, 13)
    assert sum(o.span.number == SHUKLA_DWADASI for o in found) in (12, 13)
    assert [o.day for o in found] == sorted(o.day for o in found)


# --- Synthetic cases ----------------------------------------------------------


def _synthetic(starts_utc: list[str], first_tithi: int) -> TithiTable:
    stamps = [int(datetime.fromisoformat(s).replace(tzinfo=timezone.utc).timestamp()) for s in starts_utc]
    return TithiTable(first_tithi, stamps)


def test_daylight_measure_falls_back_to_civil_when_tithi_is_all_night():
    # UTC zone, sunrise 06:00, sunset 18:00 every day.
    utc = timezone.utc
    table = _synthetic(
        ["2030-01-01T05:00", "2030-01-01T19:00", "2030-01-02T04:00", "2030-01-03T05:00"], 1
    )
    cal = TithiCalendar(
        table,
        utc,
        lambda d: datetime(d.year, d.month, d.day, 6, tzinfo=utc),
        lambda d: datetime(d.year, d.month, d.day, 18, tzinfo=utc),
        ObservanceRules(measure=DayMeasure.DAYLIGHT),
    )
    night = table.span(1)  # 19:00 -> 04:00, no sunrise, no daylight
    assert night.number == 2
    # Civil cover: 5 h on Jan 1, 4 h on Jan 2.
    assert [o.day for o in cal.observances_of(night)] == [date(2030, 1, 1)]


def test_other_location_with_astral():
    """New York: every Amavasya in 2027 still maps to exactly one day."""
    from astral import LocationInfo
    from astral.location import Location

    loc = Location(LocationInfo("NYC", "US", "America/New_York", 40.7128, -74.0060))
    table = TithiTable.from_file(DATA_FILE)
    cal = TithiCalendar(
        table,
        ZoneInfo("America/New_York"),
        lambda d: loc.sunrise(d, local=True),
        lambda d: loc.sunset(d, local=True),
    )
    found = cal.observances(date(2027, 1, 1), date(2027, 12, 31), [AMAVASYA])
    assert len(found) in (12, 13)
    for obs in found:
        start_day, end_day = cal.local_date(obs.span.start), cal.local_date(obs.span.end)
        assert start_day <= obs.day <= end_day
