"""Keeps the current tithi state and notifies entities when it changes."""

from __future__ import annotations

import logging
from collections.abc import Callable
from datetime import date, datetime, timedelta
from typing import TypeVar

from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.helpers.event import async_track_point_in_utc_time
from homeassistant.util import dt as dt_util

from .const import DOMAIN
from .tithi_data import DataRangeError, Observance, TithiCalendar, TithiSpan

_LOGGER = logging.getLogger(__name__)
_T = TypeVar("_T")


class TithiManager:
    """Recomputes state at each tithi change and at local midnight."""

    def __init__(
        self, hass: HomeAssistant, entry_id: str, calendar: TithiCalendar, tracked: list[int]
    ) -> None:
        self.hass = hass
        self.entry_id = entry_id
        self.calendar = calendar
        self.tracked = tracked
        self.signal = f"{DOMAIN}_{entry_id}_update"

        self.today: date = dt_util.now().date()
        self.current: TithiSpan | None = None
        self.next_span: TithiSpan | None = None
        self.udaya: TithiSpan | None = None
        self.sunrise: datetime | None = None
        self.skipped_today: list[TithiSpan] = []
        self.observed_today: dict[int, Observance | None] = {}
        self.upcoming: dict[int, Observance | None] = {}

        self._unsub: CALLBACK_TYPE | None = None
        self._warned_out_of_range = False

    @property
    def valid_until(self) -> datetime:
        return self.calendar.table.valid_until

    @callback
    def async_start(self) -> None:
        self._refresh()

    @callback
    def async_stop(self) -> None:
        if self._unsub:
            self._unsub()
            self._unsub = None

    @callback
    def _refresh(self, _now: datetime | None = None) -> None:
        self._unsub = None
        cal = self.calendar
        now = dt_util.utcnow()
        self.today = cal.local_date(now)
        tomorrow = self.today + timedelta(days=1)

        self.current = self._safe(cal.current, now)
        self.next_span = self._safe(cal.current, self.current.end) if self.current else None
        self.udaya = self._safe(cal.udaya, self.today)
        self.sunrise = cal.sunrise(self.today)
        self.skipped_today = self._skipped_between(self.today, tomorrow)
        for number in self.tracked:
            self.observed_today[number] = self._safe(cal.observance_on, number, self.today)
            self.upcoming[number] = self._safe(cal.next_observance, number, tomorrow)

        if self.current is None and not self._warned_out_of_range:
            _LOGGER.warning(
                "No tithi data for %s; bundled data covers %s to %s. "
                "Update the integration to get newer data",
                now.isoformat(),
                cal.table.valid_from.date(),
                cal.table.valid_until.date(),
            )
            self._warned_out_of_range = True

        async_dispatcher_send(self.hass, self.signal)

        next_update = cal.midnight(tomorrow)
        if self.current is not None:
            next_update = min(next_update, self.current.end)
        self._unsub = async_track_point_in_utc_time(
            self.hass, self._refresh, dt_util.as_utc(next_update)
        )

    def _skipped_between(self, day: date, next_day: date) -> list[TithiSpan]:
        """Tithis that start and end between this day's sunrise and the next."""
        rise, next_rise = self.calendar.sunrise(day), self.calendar.sunrise(next_day)
        if rise is None or next_rise is None:
            return []
        return [
            span
            for span in self.calendar.table.spans(rise, next_rise)
            if rise < span.start and span.end <= next_rise
        ]

    @staticmethod
    def _safe(func: Callable[..., _T], *args) -> _T | None:
        try:
            return func(*args)
        except DataRangeError:
            return None
