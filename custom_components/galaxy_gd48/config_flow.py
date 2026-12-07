"""Configuration par l'interface."""
from __future__ import annotations

import voluptuous as vol

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult

from homeassistant.config_entries import OptionsFlow

from .const import (
    CONF_ACCOUNT, CONF_ALT_ACK, CONF_CLIENT_CODE, CONF_CMD_CODE, CONF_COMM_TIMEOUT, CONF_KEYPAD_CODE, CONF_MODULE_HOST,
    DEFAULT_COMM_TIMEOUT_MIN, DEFAULT_PORT, DOMAIN, CONF_PORT,
)


class GalaxyConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    @staticmethod
    def async_get_options_flow(config_entry):
        return GalaxyOptionsFlow()

    async def async_step_user(self, user_input: dict | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            await self.async_set_unique_id(str(user_input[CONF_PORT]))
            self._abort_if_unique_id_configured()
            return self.async_create_entry(title=f"Galaxy GD48 (port {user_input[CONF_PORT]})", data=user_input)

        schema = vol.Schema(
            {
                vol.Required(CONF_PORT, default=DEFAULT_PORT): vol.All(int, vol.Range(min=1, max=65535)),
                vol.Optional(CONF_ACCOUNT, default=""): str,
                vol.Required(CONF_ALT_ACK, default=False): bool,
            }
        )
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)


class GalaxyOptionsFlow(OptionsFlow):
    """Supervision et commandes. Les codes ne sont stockés que dans Home Assistant."""

    async def async_step_init(self, user_input: dict | None = None) -> ConfigFlowResult:
        if user_input is not None:
            return self.async_create_entry(data=user_input)
        cur = {**self.config_entry.data, **self.config_entry.options}
        schema = vol.Schema(
            {
                vol.Required(CONF_COMM_TIMEOUT, default=cur.get(CONF_COMM_TIMEOUT, DEFAULT_COMM_TIMEOUT_MIN)): vol.All(
                    int, vol.Range(min=5, max=1440)
                ),
                vol.Optional(CONF_CLIENT_CODE, default=cur.get(CONF_CLIENT_CODE, cur.get(CONF_ACCOUNT, ""))): str,
                vol.Optional(CONF_MODULE_HOST, default=cur.get(CONF_MODULE_HOST, "")): str,
                vol.Optional(CONF_KEYPAD_CODE, default=cur.get(CONF_KEYPAD_CODE, "")): str,
                vol.Optional(CONF_CMD_CODE, default=cur.get(CONF_CMD_CODE, "")): str,
            }
        )
        return self.async_show_form(step_id="init", data_schema=schema)
