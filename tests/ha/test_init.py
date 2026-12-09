"""Integration tests against a real Home Assistant core (pytest-homeassistant-custom-component)."""

from __future__ import annotations

from datetime import datetime, timedelta

import pytest
from freezegun.api import FrozenDateTimeFactory
from homeassistant.config_entries import SOURCE_USER
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import async_fire_time_changed

from custom_components.hindu_tithi.const import (
    CONF_DAY_MEASURE,
    CONF_KSHAYA_RULE,
    CONF_TRACKED_TITHIS,
    CONF_VRIDDHI_RULE,
    DOMAIN,
)

OPTIONS = {
    CONF_TRACKED_TITHIS: ["30", "12"],
    CONF_KSHAYA_RULE: "most_of_day",
    CONF_VRIDDHI_RULE: "most_of_day",
    CONF_DAY_MEASURE: "civil",
}
AMAVASYA = "binary_sensor.hindu_calendar_amavasya"
DWADASI = "binary_sensor.hindu_calendar_shukla_dwadasi"


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    yield


@pytest.fixture
async def tirupati(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> HomeAssistant:
    await hass.config.async_set_time_zone("Asia/Kolkata")
    hass.config.latitude = 13.629065
    hass.config.longitude = 79.424446
    hass.config.elevation = 0
    # 2024-02-09 12:00 IST: a kshaya Amavasya (08:02 -> 04:29 next day, no sunrise).
    freezer.move_to("2024-02-09T06:30:00+00:00")
    return hass


async def _setup(hass: HomeAssistant, options: dict = OPTIONS):
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    assert result["type"] is FlowResultType.FORM
    result = await hass.config_entries.flow.async_configure(result["flow_id"], options)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    return result["result"]


async def test_states_on_kshaya_amavasya(tirupati: HomeAssistant) -> None:
    hass = tirupati
    await _setup(hass)

    tithi = hass.states.get("sensor.hindu_calendar_tithi")
    assert tithi.state == "Amavasya"
    assert tithi.attributes["tithi_number"] == 30
    assert tithi.attributes["next_tithi"] == "Shukla Pratipada"

    # Today's sunrise was still in Krishna Chaturdashi; Amavasya is skipped.
    udaya = hass.states.get("sensor.hindu_calendar_udaya_tithi")
    assert udaya.state == "Krishna Chaturdashi"
    assert udaya.attributes["kshaya_tithi"] == ["Amavasya"]

    amavasya = hass.states.get(AMAVASYA)
    assert amavasya.state == "on"
    assert amavasya.attributes["rule"] == "kshaya"

    dwadasi = hass.states.get(DWADASI)
    assert dwadasi.state == "off"
    assert dwadasi.attributes["next_date"].isoformat() == "2024-02-21"

    obs_cal = hass.states.get("calendar.hindu_calendar_observances")
    assert obs_cal.state == "on"
    assert obs_cal.attributes["message"] == "Amavasya"
    assert hass.states.get("calendar.hindu_calendar_tithis").attributes["message"] == "Amavasya"


async def test_updates_at_transition_and_midnight(
    tirupati: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    hass = tirupati
    await _setup(hass)

    # Amavasya ends 2024-02-10 04:29:13 IST; midnight comes first.
    midnight = dt_util.parse_datetime("2024-02-10T00:00:01+05:30")
    freezer.move_to(midnight)
    async_fire_time_changed(hass, midnight)
    await hass.async_block_till_done()
    assert hass.states.get(AMAVASYA).state == "off"
    assert hass.states.get("sensor.hindu_calendar_tithi").state == "Amavasya"

    after = dt_util.parse_datetime("2024-02-10T04:29:15+05:30")
    freezer.move_to(after)
    async_fire_time_changed(hass, after)
    await hass.async_block_till_done()
    assert hass.states.get("sensor.hindu_calendar_tithi").state == "Shukla Pratipada"


async def test_calendar_events(tirupati: HomeAssistant) -> None:
    hass = tirupati
    await _setup(hass)

    response = await hass.services.async_call(
        "calendar",
        "get_events",
        {
            "entity_id": "calendar.hindu_calendar_observances",
            "start_date_time": "2024-02-01T00:00:00+05:30",
            "end_date_time": "2024-03-01T00:00:00+05:30",
        },
        blocking=True,
        return_response=True,
    )
    events = response["calendar.hindu_calendar_observances"]["events"]
    assert [(e["start"], e["summary"]) for e in events] == [
        ("2024-02-09", "Amavasya"),
        ("2024-02-21", "Shukla Dwadasi"),
    ]

    response = await hass.services.async_call(
        "calendar",
        "get_events",
        {
            "entity_id": "calendar.hindu_calendar_tithis",
            "start_date_time": "2024-02-09T00:00:00+05:30",
            "end_date_time": "2024-02-11T00:00:00+05:30",
        },
        blocking=True,
        return_response=True,
    )
    names = [e["summary"] for e in response["calendar.hindu_calendar_tithis"]["events"]]
    assert names == ["Krishna Chaturdashi", "Amavasya", "Shukla Pratipada"]


async def test_options_change_rules_and_tracked(tirupati: HomeAssistant) -> None:
    hass = tirupati
    entry = await _setup(hass)

    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["type"] is FlowResultType.FORM
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {**OPTIONS, CONF_TRACKED_TITHIS: ["30"], CONF_KSHAYA_RULE: "end_day"}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()

    # End-day rule moves the kshaya Amavasya to 10 Feb.
    amavasya = hass.states.get(AMAVASYA)
    assert amavasya.state == "off"
    assert amavasya.attributes["next_date"].isoformat() == "2024-02-10"

    registry = er.async_get(hass)
    assert registry.async_get(DWADASI) is None
    assert hass.states.get(DWADASI) is None


async def test_sunrise_is_on_local_date_far_east(
    hass: HomeAssistant, freezer: FrozenDateTimeFactory
) -> None:
    """Auckland is UTC+13 in summer: local sunrise falls on the previous UTC date."""
    await hass.config.async_set_time_zone("Pacific/Auckland")
    hass.config.latitude, hass.config.longitude, hass.config.elevation = -36.85, 174.76, 0
    freezer.move_to("2026-01-15T00:00:00+13:00")
    await _setup(hass)

    sunrise = hass.states.get("sensor.hindu_calendar_udaya_tithi").attributes["sunrise"]
    assert sunrise.date().isoformat() == "2026-01-15"
    assert 5 <= sunrise.hour <= 7


async def test_single_instance(tirupati: HomeAssistant) -> None:
    hass = tirupati
    await _setup(hass)
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "single_instance_allowed"


async def test_unload(tirupati: HomeAssistant) -> None:
    hass = tirupati
    entry = await _setup(hass)
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    assert hass.states.get("sensor.hindu_calendar_tithi").state == "unavailable"
