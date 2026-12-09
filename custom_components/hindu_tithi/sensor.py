"""Current tithi and udaya (sunrise) tithi sensors."""

from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.util import dt as dt_util

from . import HinduTithiConfigEntry
from .entity import HinduTithiEntity, moon_icon
from .tithi_data import TITHI_NAMES, TithiSpan


async def async_setup_entry(
    hass: HomeAssistant, entry: HinduTithiConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    manager = entry.runtime_data
    async_add_entities([CurrentTithiSensor(manager, "tithi"), UdayaTithiSensor(manager, "udaya")])


def _span_attributes(span: TithiSpan, prefix: str = "") -> dict[str, Any]:
    return {
        f"{prefix}tithi_number": span.number,
        f"{prefix}paksha": span.paksha,
        f"{prefix}paksha_tithi": span.paksha_tithi,
        f"{prefix}start": dt_util.as_local(span.start),
        f"{prefix}end": dt_util.as_local(span.end),
    }


class _TithiSensorBase(HinduTithiEntity, SensorEntity):
    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = list(TITHI_NAMES.values())

    def _span(self) -> TithiSpan | None:
        raise NotImplementedError

    @property
    def native_value(self) -> str | None:
        span = self._span()
        return span.name if span else None

    @property
    def icon(self) -> str:
        span = self._span()
        return moon_icon(span.number) if span else "mdi:moon-waning-crescent"


class CurrentTithiSensor(_TithiSensorBase):
    """The tithi in effect right now; changes at the exact transition."""

    _attr_name = "Tithi"

    def _span(self) -> TithiSpan | None:
        return self.manager.current

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        attrs: dict[str, Any] = {"data_valid_until": dt_util.as_local(self.manager.valid_until)}
        if span := self.manager.current:
            attrs |= _span_attributes(span)
        if nxt := self.manager.next_span:
            attrs["next_tithi"] = nxt.name
        return attrs


class UdayaTithiSensor(_TithiSensorBase):
    """The tithi at today's local sunrise; changes at local midnight."""

    _attr_name = "Udaya tithi"

    def _span(self) -> TithiSpan | None:
        return self.manager.udaya

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        manager = self.manager
        attrs: dict[str, Any] = {
            "sunrise": dt_util.as_local(manager.sunrise) if manager.sunrise else None,
            # A tithi that begins and ends between today's and tomorrow's sunrise.
            "kshaya_tithi": [span.name for span in manager.skipped_today] or None,
        }
        if span := manager.udaya:
            attrs |= _span_attributes(span, "tithi_")
        return attrs
