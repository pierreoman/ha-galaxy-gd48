"""Boutons de commande : Arrêt, MES Totale, MES Partielle, MES Forcée."""
from __future__ import annotations

import logging

from homeassistant.components.button import ButtonEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import commander
from .const import CONF_CMD_CODE, CONF_MODULE_HOST, DOMAIN
from .entity import GalaxyEntity

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback) -> None:
    hub = hass.data[DOMAIN][entry.entry_id]
    async_add_entities(
        [
            GalaxyButton(hub, "arret", "Arrêt", "mdi:shield-off-outline", commander.ACTION_OFF),
            GalaxyButton(hub, "totale", "MES Totale", "mdi:shield-home-outline", commander.ACTION_TOTAL),
            GalaxyButton(hub, "partielle", "MES Partielle", "mdi:shield-moon-outline", commander.ACTION_PARTIAL),
            GalaxyButton(hub, "forcee", "MES Forcée", "mdi:shield-lock", commander.ACTION_FORCE),
        ]
    )


class GalaxyButton(GalaxyEntity, ButtonEntity):
    def __init__(self, hub, key: str, name: str, icon: str, action: int) -> None:
        super().__init__(hub)
        self._action = action
        self._attr_name = name
        self._attr_icon = icon
        self._attr_unique_id = f"{hub.entry.entry_id}_btn_{key}"

    async def async_press(self) -> None:
        opts = self._hub.options
        host = (opts.get(CONF_MODULE_HOST) or self._hub.server.last_peer_ip or "").strip()
        code = (opts.get(CONF_CMD_CODE) or "").strip()
        if not host or not code:
            raise HomeAssistantError(
                "Renseignez l'IP du module et le code distant : Appareils et services > Galaxy GD48 > Configurer."
            )
        if self._action == commander.ACTION_OFF:
            ok, detail = await commander.stop_and_acknowledge(host, code)
        else:
            ok, detail = await commander.send_action(host, code, self._action)
        if not ok:
            _LOGGER.warning("Commande %s : échec (%s)", self._attr_name, detail)
            raise HomeAssistantError(f"{self._attr_name} : {detail}")
        _LOGGER.info("Commande %s envoyée", self._attr_name)
