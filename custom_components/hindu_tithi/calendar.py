"""Two calendars: every tithi with exact times, and all-day observances of tracked tithis."""

from __future__ import annotations

from datetime import datetime, timedelta

from homeassistant.components.calendar import CalendarEntity, CalendarEvent
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.util import dt as dt_util

from . import HinduTithiConfigEntry
from .entity import HinduTithiEntity
from .tithi_data import Observance, ObservanceKind, TithiSpan

_RULE_TEXT = {
    ObservanceKind.UDAYA: "Present at sunrise (udaya tithi).",
    ObservanceKind.KSHAYA: "Present at no sunrise (kshaya); day chosen by your kshaya setting.",
    ObservanceKind.VRIDDHI: "Present at two sunrises (vriddhi); day chosen by your vriddhi setting.",
}


async def async_setup_entry(
    hass: HomeAssistant, entry: HinduTithiConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    manager = entry.runtime_data
    async_add_entities(
        [TithiCalendarEntity(manager, "calendar_tithis"), ObservanceCalendarEntity(manager, "calendar_observances")]
    )


def _fmt(moment: datetime) -> str:
    return dt_util.as_local(moment).strftime("%a %d %b %H:%M")


def _span_event(span: TithiSpan) -> CalendarEvent:
    return CalendarEvent(
        start=dt_util.as_local(span.start),
        end=dt_util.as_local(span.end),
        summary=span.name,
        description=f"{span.paksha} paksha, tithi {span.paksha_tithi} (number {span.number} of 30).",
        uid=f"tithi-{int(span.start.timestamp())}",
    )


def _observance_event(obs: Observance) -> CalendarEvent:
    span = obs.span
    return CalendarEvent(
        start=obs.day,
        end=obs.day + timedelta(days=1),
        summary=span.name,
        description=(
            f"{_RULE_TEXT[obs.kind]}\n"
            f"Tithi runs {_fmt(span.start)} to {_fmt(span.end)}."
        ),
        uid=f"observance-{span.number}-{obs.day.isoformat()}",
    )


class TithiCalendarEntity(HinduTithiEntity, CalendarEntity):
    """Every tithi, from its exact start to its exact end."""

    _attr_name = "Tithis"
    _attr_icon = "mdi:calendar-clock"

    @property
    def event(self) -> CalendarEvent | None:
        span = self.manager.current
        return _span_event(span) if span else None

    async def async_get_events(
        self, hass: HomeAssistant, start_date: datetime, end_date: datetime
    ) -> list[CalendarEvent]:
        return [_span_event(span) for span in self.manager.calendar.table.spans(start_date, end_date)]


class ObservanceCalendarEntity(HinduTithiEntity, CalendarEntity):
    """All-day events on the day each tracked tithi is observed."""

    _attr_name = "Observances"
    _attr_icon = "mdi:calendar-star"

    @property
    def event(self) -> CalendarEvent | None:
        manager = self.manager
        today = [obs for obs in manager.observed_today.values() if obs]
        if today:
            return _observance_event(min(today, key=lambda o: o.span.number))
        upcoming = [obs for obs in manager.upcoming.values() if obs]
        if upcoming:
            return _observance_event(min(upcoming, key=lambda o: (o.day, o.span.number)))
        return None

    async def async_get_events(
        self, hass: HomeAssistant, start_date: datetime, end_date: datetime
    ) -> list[CalendarEvent]:
        cal = self.manager.calendar
        first = cal.local_date(start_date)
        last = cal.local_date(end_date - timedelta(microseconds=1))
        return [
            _observance_event(obs)
            for obs in cal.observances(first, last, self.manager.tracked)
        ]
