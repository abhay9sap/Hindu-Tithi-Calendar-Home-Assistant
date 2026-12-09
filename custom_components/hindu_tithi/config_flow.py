"""Setup and settings screens for the Hindu Tithi Calendar integration."""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.core import callback
from homeassistant.helpers.selector import (
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
)

from .const import (
    CONF_DAY_MEASURE,
    CONF_KSHAYA_RULE,
    CONF_TRACKED_TITHIS,
    CONF_VRIDDHI_RULE,
    DEFAULT_OPTIONS,
    DOMAIN,
)
from .tithi_data import TITHI_NAMES, DayMeasure, KshayaRule, VriddhiRule

TITLE = "Hindu Tithi Calendar"


def _rule_selector(key: str, values: list[str]) -> SelectSelector:
    return SelectSelector(
        SelectSelectorConfig(options=values, translation_key=key, mode=SelectSelectorMode.LIST)
    )


def _schema(values: dict[str, Any]) -> vol.Schema:
    return vol.Schema(
        {
            vol.Optional(CONF_TRACKED_TITHIS, default=values[CONF_TRACKED_TITHIS]): SelectSelector(
                SelectSelectorConfig(
                    options=[
                        SelectOptionDict(value=str(number), label=name)
                        for number, name in TITHI_NAMES.items()
                    ],
                    multiple=True,
                    mode=SelectSelectorMode.DROPDOWN,
                )
            ),
            vol.Required(CONF_KSHAYA_RULE, default=values[CONF_KSHAYA_RULE]): _rule_selector(
                CONF_KSHAYA_RULE, [rule.value for rule in KshayaRule]
            ),
            vol.Required(CONF_VRIDDHI_RULE, default=values[CONF_VRIDDHI_RULE]): _rule_selector(
                CONF_VRIDDHI_RULE, [rule.value for rule in VriddhiRule]
            ),
            vol.Required(CONF_DAY_MEASURE, default=values[CONF_DAY_MEASURE]): _rule_selector(
                CONF_DAY_MEASURE, [measure.value for measure in DayMeasure]
            ),
        }
    )


class HinduTithiConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            return self.async_create_entry(title=TITLE, data={}, options=user_input)
        return self.async_show_form(step_id="user", data_schema=_schema(DEFAULT_OPTIONS))

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        return HinduTithiOptionsFlow()


class HinduTithiOptionsFlow(OptionsFlow):
    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            return self.async_create_entry(data=user_input)
        current = {**DEFAULT_OPTIONS, **self.config_entry.options}
        return self.async_show_form(step_id="init", data_schema=_schema(current))
