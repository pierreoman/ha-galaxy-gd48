"""Boutons de commande : MES Totale, MES Partielle, Arrêt (+ diagnostic en lecture seule)."""
from __future__ import annotations

import asyncio
import logging

from homeassistant.components.button import ButtonEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import commander
from .const import CONF_CMD_CODE, CONF_GROUP, CONF_MODULE_HOST, DOMAIN
from .entity import GalaxyEntity

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback) -> None:
    hub = hass.data[DOMAIN][entry.entry_id]
    async_add_entities(
        [
            GalaxyButton(hub, "totale", "MES Totale", "mdi:shield-lock", commander.ACTION_FORCE),
            GalaxyButton(hub, "partielle", "MES Partielle", "mdi:shield-half-full", commander.ACTION_PARTIAL),
            GalaxyButton(hub, "arret", "Arrêt", "mdi:shield-off", commander.ACTION_OFF),
            GalaxyButton(hub, "diag", "Test liaison commande (lecture)", "mdi:lan-connect", None),
            GalaxyButton(hub, "zones", "Etat brut des zones (lecture)", "mdi:door-open", -1),
        ]
    )


class GalaxyButton(GalaxyEntity, ButtonEntity):
    def __init__(self, hub, key: str, name: str, icon: str, action: int | None) -> None:
        super().__init__(hub)
        self._action = action
        self._attr_name = name
        self._attr_icon = icon
        self._attr_unique_id = f"{hub.entry.entry_id}_btn_{key}"
        if action is None or action == -1:
            self._attr_entity_category = EntityCategory.DIAGNOSTIC

    async def async_press(self) -> None:
        opts = self._hub.options
        host = (opts.get(CONF_MODULE_HOST) or self._hub.server.last_peer_ip or "").strip()
        code = (opts.get(CONF_CMD_CODE) or "").strip()
        if not host or not code:
            raise HomeAssistantError(
                "Renseignez le code et l'IP du module : Appareils et services > Galaxy GD48 > Configurer."
            )
        port = commander.COMMAND_PORT
        group = int(opts.get(CONF_GROUP, 0))
        if self._action is None:
            # Lecture seule : état de tous les groupes, puis des groupes 1 à 4 (une connexion à la fois).
            for g in (0, 1, 2, 3, 4):
                ok, detail = await commander.read_state(host, port, code, g)
                _LOGGER.warning("Diagnostic état groupe %s -> %s : %s", g or "tous", "OK" if ok else "ÉCHEC", detail)
                await asyncio.sleep(3)
            return
        if self._action == -1:
            ok, detail = await commander.read_zones(host, port, code)
            _LOGGER.warning("Diagnostic zones -> %s : %s", "OK" if ok else "ÉCHEC", detail)
            return
        if self._action == commander.ACTION_OFF:
            ok, detail = await commander.stop_and_acknowledge(host, port, code, group)
        else:
            ok, detail = await commander.send_action(host, port, code, self._action, group)
        _LOGGER.warning("Commande %s (groupe %s) -> %s : %s", self._attr_name, group or "tous", "OK" if ok else "ÉCHEC", detail)
        if not ok:
            raise HomeAssistantError(f"{self._attr_name} : {detail}")
