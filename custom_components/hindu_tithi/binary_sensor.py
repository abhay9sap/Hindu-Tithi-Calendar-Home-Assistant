"""One binary sensor per tracked tithi: on for the whole local day it is observed."""

from __future__ import annotations

from typing import Any

from homeassistant.components.binary_sensor import BinarySensorEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.util import dt as dt_util

from . import HinduTithiConfigEntry
from .entity import HinduTithiEntity, moon_icon
from .manager import TithiManager
from .tithi_data import tithi_name


async def async_setup_entry(
    hass: HomeAssistant, entry: HinduTithiConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    manager = entry.runtime_data
    async_add_entities(ObservanceSensor(manager, number) for number in manager.tracked)


class ObservanceSensor(HinduTithiEntity, BinarySensorEntity):
    """On from local midnight to midnight on the observance day."""

    def __init__(self, manager: TithiManager, number: int) -> None:
        super().__init__(manager, f"observance_{number}")
        self.number = number
        self._attr_name = tithi_name(number)
        self._attr_icon = moon_icon(number)

    @property
    def is_on(self) -> bool:
        return self.manager.observed_today.get(self.number) is not None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        attrs: dict[str, Any] = {"tithi_number": self.number}
        if today := self.manager.observed_today.get(self.number):
            attrs |= {
                "rule": today.kind.value,
                "tithi_start": dt_util.as_local(today.span.start),
                "tithi_end": dt_util.as_local(today.span.end),
            }
        if nxt := self.manager.upcoming.get(self.number):
            attrs |= {
                "next_date": nxt.day,
                "next_rule": nxt.kind.value,
                "next_tithi_start": dt_util.as_local(nxt.span.start),
                "next_tithi_end": dt_util.as_local(nxt.span.end),
            }
        return attrs
