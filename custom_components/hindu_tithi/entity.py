"""Base entity for the Hindu Tithi Calendar integration."""

from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity import Entity

from .const import DEVICE_NAME, DOMAIN
from .manager import TithiManager


class HinduTithiEntity(Entity):
    """Updates whenever the manager recomputes."""

    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(self, manager: TithiManager, key: str) -> None:
        self.manager = manager
        self._attr_unique_id = f"{manager.entry_id}_{key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, manager.entry_id)},
            name=DEVICE_NAME,
            entry_type=DeviceEntryType.SERVICE,
        )

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        self.async_on_remove(
            async_dispatcher_connect(self.hass, self.manager.signal, self.async_write_ha_state)
        )


def moon_icon(number: int) -> str:
    if number == 15:
        return "mdi:moon-full"
    if number == 30:
        return "mdi:moon-new"
    return "mdi:moon-waxing-crescent" if number < 15 else "mdi:moon-waning-crescent"
