"""Configuration par l'interface."""
from __future__ import annotations

import voluptuous as vol

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult

from .const import (
    CONF_ACCOUNT, CONF_ALT_ACK, CONF_PORT, CONF_ZONE_FIRST, CONF_ZONE_LAST, DEFAULT_PORT, DEFAULT_ZONE_FIRST,
    DEFAULT_ZONE_LAST, DOMAIN,
)


class GalaxyConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(self, user_input: dict | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            if user_input[CONF_ZONE_LAST] < user_input[CONF_ZONE_FIRST]:
                errors["base"] = "zone_range"
            else:
                await self.async_set_unique_id(str(user_input[CONF_PORT]))
                self._abort_if_unique_id_configured()
                return self.async_create_entry(title=f"Galaxy GD48 (port {user_input[CONF_PORT]})", data=user_input)

        schema = vol.Schema(
            {
                vol.Required(CONF_PORT, default=DEFAULT_PORT): vol.All(int, vol.Range(min=1, max=65535)),
                vol.Optional(CONF_ACCOUNT, default=""): str,
                vol.Required(CONF_ZONE_FIRST, default=DEFAULT_ZONE_FIRST): int,
                vol.Required(CONF_ZONE_LAST, default=DEFAULT_ZONE_LAST): int,
                vol.Required(CONF_ALT_ACK, default=False): bool,
            }
        )
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)
