"""Config flow for IGLU Modbus."""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.const import CONF_HOST, CONF_PORT
from homeassistant.core import callback
from homeassistant.helpers.selector import BooleanSelector, NumberSelector, NumberSelectorConfig, NumberSelectorMode, SelectSelector, SelectSelectorConfig, SelectSelectorMode, TextSelector, TextSelectorConfig, TextSelectorType

from .const import (
    CONF_AUTO_LOCK,
    CONF_CODE,
    CONF_LANGUAGE,
    DEFAULT_LANGUAGE,
    LANGUAGES,
    DEFAULT_AUTO_LOCK,
    CONF_ADDRESS_OFFSET,
    CONF_BIT_OFFSET,
    CONF_FAST_INTERVAL,
    CONF_UNIT_ID,
    CONF_WORD_ORDER,
    DEFAULT_ADDRESS_OFFSET,
    DEFAULT_BIT_OFFSET,
    DEFAULT_FAST_INTERVAL,
    DEFAULT_PORT,
    DEFAULT_UNIT_ID,
    DEFAULT_WORD_ORDER,
    DOMAIN,
    WORD_ORDER_AUTO,
    WORD_ORDER_HI_LO,
    WORD_ORDER_LO_HI,
)
from .notifier import CONF_NOTIFY_HA, CONF_NOTIFY_WARNINGS
from .migrate import legacy_entries, legacy_loaded
from .modbus import ModbusError, ModbusTcpClient

SW_VERSION_ADDR = 10  # documented address, scale 0.0001


async def _probe(host: str, port: int, unit: int, offset: int) -> float:
    """Read the software version to validate the connection."""
    client = ModbusTcpClient(host, port)
    try:
        words = await client.read_holding(unit, SW_VERSION_ADDR + offset, 1)
    finally:
        await client.close()
    return round(words[0] * 0.0001, 4)


class IgluConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        old = legacy_entries(self.hass)
        old_conf = {**old[0].data} if old else {}
        if user_input is not None and legacy_loaded(self.hass):
            errors["base"] = "old_integration_active"  # one Modbus client at a time
        elif user_input is not None:
            await self.async_set_unique_id(f"{user_input[CONF_HOST]}:{user_input[CONF_PORT]}:{user_input[CONF_UNIT_ID]}")
            self._abort_if_unique_id_configured()
            try:
                sw = await _probe(
                    user_input[CONF_HOST], user_input[CONF_PORT], user_input[CONF_UNIT_ID], DEFAULT_ADDRESS_OFFSET
                )
            except ModbusError:
                errors["base"] = "cannot_connect"
            except Exception:  # noqa: BLE001
                errors["base"] = "unknown"
            else:
                # settings of the old integration (poll interval, offsets, control code ...) carry over
                options = dict(old[0].options) if old else {}
                data = {k: v for k, v in user_input.items() if k != CONF_LANGUAGE}
                options[CONF_LANGUAGE] = user_input.get(CONF_LANGUAGE, DEFAULT_LANGUAGE)
                return self.async_create_entry(
                    title=f"IGLU Mono 8 ({user_input[CONF_HOST]}, SW {sw})", data=data, options=options
                )

        schema = vol.Schema(
            {
                vol.Required(CONF_HOST, default=old_conf.get(CONF_HOST, "")): str,
                vol.Required(CONF_PORT, default=old_conf.get(CONF_PORT, DEFAULT_PORT)): int,
                vol.Required(CONF_UNIT_ID, default=old_conf.get(CONF_UNIT_ID, DEFAULT_UNIT_ID)): vol.All(
                    NumberSelector(NumberSelectorConfig(min=0, max=247, step=1, mode=NumberSelectorMode.BOX)), vol.Coerce(int)
                ),
                vol.Required(CONF_LANGUAGE, default=(old[0].options.get(CONF_LANGUAGE, DEFAULT_LANGUAGE) if old else DEFAULT_LANGUAGE)): SelectSelector(SelectSelectorConfig(options=LANGUAGES, mode=SelectSelectorMode.DROPDOWN, translation_key="language")),
            }
        )
        return self.async_show_form(
            step_id="user", data_schema=schema, errors=errors, description_placeholders={"takeover": "yes" if old else "no"}
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        return IgluOptionsFlow()


class IgluOptionsFlow(OptionsFlow):
    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            code = str(user_input.get(CONF_CODE, "") or "").strip()
            if code and not code.isdigit():
                errors[CONF_CODE] = "code_digits"
            else:
                return self.async_create_entry(data={**user_input, CONF_CODE: code})
        opts = self.config_entry.options
        schema = vol.Schema(
            {
                vol.Required(CONF_LANGUAGE, default=opts.get(CONF_LANGUAGE, DEFAULT_LANGUAGE)): SelectSelector(SelectSelectorConfig(options=LANGUAGES, mode=SelectSelectorMode.DROPDOWN, translation_key="language")),
                vol.Optional(CONF_NOTIFY_HA, default=opts.get(CONF_NOTIFY_HA, True)): BooleanSelector(),
                vol.Optional(CONF_NOTIFY_WARNINGS, default=opts.get(CONF_NOTIFY_WARNINGS, True)): BooleanSelector(),
                vol.Required(CONF_FAST_INTERVAL, default=opts.get(CONF_FAST_INTERVAL, DEFAULT_FAST_INTERVAL)): vol.All(
                    int, vol.Range(min=5, max=300)
                ),
                vol.Required(
                    CONF_ADDRESS_OFFSET, default=opts.get(CONF_ADDRESS_OFFSET, DEFAULT_ADDRESS_OFFSET)
                ): vol.All(
                    NumberSelector(NumberSelectorConfig(min=-1, max=1, step=1, mode=NumberSelectorMode.BOX)), vol.Coerce(int)
                ),
                vol.Required(CONF_BIT_OFFSET, default=opts.get(CONF_BIT_OFFSET, DEFAULT_BIT_OFFSET)): vol.All(
                    NumberSelector(NumberSelectorConfig(min=-1, max=1, step=1, mode=NumberSelectorMode.BOX)), vol.Coerce(int)
                ),
                vol.Optional(CONF_CODE, description={"suggested_value": opts.get(CONF_CODE, "")}): TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD)),
                vol.Required(CONF_AUTO_LOCK, default=opts.get(CONF_AUTO_LOCK, DEFAULT_AUTO_LOCK)): vol.All(
                    int, vol.Range(min=0, max=1440)
                ),
                vol.Required(CONF_WORD_ORDER, default=opts.get(CONF_WORD_ORDER, DEFAULT_WORD_ORDER)): SelectSelector(
                    SelectSelectorConfig(
                        options=[WORD_ORDER_AUTO, WORD_ORDER_HI_LO, WORD_ORDER_LO_HI],
                        mode=SelectSelectorMode.DROPDOWN,
                        translation_key="word_order",
                    )
                ),
            }
        )
        return self.async_show_form(step_id="init", data_schema=schema, errors=errors)
