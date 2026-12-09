"""Hindu Tithi Calendar: tithi sensors, observance days and calendars."""

from __future__ import annotations

from datetime import date, datetime

import astral
import astral.sun
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EVENT_CORE_CONFIG_UPDATE, Platform
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util

from .const import (
    CONF_DAY_MEASURE,
    CONF_KSHAYA_RULE,
    CONF_TRACKED_TITHIS,
    CONF_VRIDDHI_RULE,
    DATA_FILE,
    DEFAULT_OPTIONS,
)
from .manager import TithiManager
from .tithi_data import (
    DayMeasure,
    KshayaRule,
    ObservanceRules,
    TithiCalendar,
    TithiTable,
    VriddhiRule,
)

PLATFORMS = [Platform.SENSOR, Platform.BINARY_SENSOR, Platform.CALENDAR]

type HinduTithiConfigEntry = ConfigEntry[TithiManager]


async def async_setup_entry(hass: HomeAssistant, entry: HinduTithiConfigEntry) -> bool:
    table = await hass.async_add_executor_job(TithiTable.from_file, DATA_FILE)
    options = {**DEFAULT_OPTIONS, **entry.options}
    tracked = sorted(int(n) for n in options[CONF_TRACKED_TITHIS])

    observer = astral.Observer(hass.config.latitude, hass.config.longitude, hass.config.elevation)
    tz = dt_util.get_time_zone(hass.config.time_zone)

    # Passing the local zone makes astral return the sunrise on that local date
    # (with UTC it can return the previous/next local day far from Greenwich).
    def sunrise(day: date) -> datetime | None:
        try:
            return astral.sun.sunrise(observer, day, tzinfo=tz)
        except ValueError:  # polar day/night
            return None

    def sunset(day: date) -> datetime | None:
        try:
            return astral.sun.sunset(observer, day, tzinfo=tz)
        except ValueError:
            return None

    calendar = TithiCalendar(
        table,
        tz,
        sunrise,
        sunset,
        ObservanceRules(
            kshaya=KshayaRule(options[CONF_KSHAYA_RULE]),
            vriddhi=VriddhiRule(options[CONF_VRIDDHI_RULE]),
            measure=DayMeasure(options[CONF_DAY_MEASURE]),
        ),
    )

    manager = TithiManager(hass, entry.entry_id, calendar, tracked)
    manager.async_start()
    entry.async_on_unload(manager.async_stop)
    entry.runtime_data = manager

    _remove_untracked_entities(hass, entry, tracked)
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    entry.async_on_unload(entry.add_update_listener(_async_options_updated))

    @callback
    def _core_config_updated(_event: Event) -> None:
        # Home location or time zone changed: sunrise times change.
        hass.config_entries.async_schedule_reload(entry.entry_id)

    entry.async_on_unload(hass.bus.async_listen(EVENT_CORE_CONFIG_UPDATE, _core_config_updated))
    return True


async def async_unload_entry(hass: HomeAssistant, entry: HinduTithiConfigEntry) -> bool:
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def _async_options_updated(hass: HomeAssistant, entry: HinduTithiConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)


def _remove_untracked_entities(
    hass: HomeAssistant, entry: HinduTithiConfigEntry, tracked: list[int]
) -> None:
    """Delete observance sensors for tithis that are no longer tracked."""
    registry = er.async_get(hass)
    keep = {f"{entry.entry_id}_observance_{number}" for number in tracked}
    for entity in er.async_entries_for_config_entry(registry, entry.entry_id):
        if entity.domain == Platform.BINARY_SENSOR and entity.unique_id not in keep:
            registry.async_remove(entity.entity_id)
