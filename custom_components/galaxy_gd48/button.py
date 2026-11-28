"""Boutons de commande : MES Totale, MES Partielle, Arrêt (+ diagnostic en lecture seule)."""
from __future__ import annotations

import logging

from homeassistant.components.button import ButtonEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import commander
from .const import CONF_CMD_CODE, CONF_CMD_PORT, CONF_MODULE_HOST, DEFAULT_CMD_PORT, DOMAIN
from .entity import GalaxyEntity

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback) -> None:
    hub = hass.data[DOMAIN][entry.entry_id]
    async_add_entities(
        [
            GalaxyButton(hub, "totale", "MES Totale", "mdi:shield-lock", commander.ACTION_TOTAL),
            GalaxyButton(hub, "partielle", "MES Partielle", "mdi:shield-half-full", commander.ACTION_PARTIAL),
            GalaxyButton(hub, "arret", "Arrêt", "mdi:shield-off", commander.ACTION_OFF),
            GalaxyButton(hub, "diag", "Test liaison commande (lecture)", "mdi:lan-connect", None),
        ]
    )


class GalaxyButton(GalaxyEntity, ButtonEntity):
    def __init__(self, hub, key: str, name: str, icon: str, action: int | None) -> None:
        super().__init__(hub)
        self._action = action
        self._attr_name = name
        self._attr_icon = icon
        self._attr_unique_id = f"{hub.entry.entry_id}_btn_{key}"
        if action is None:
            self._attr_entity_category = EntityCategory.DIAGNOSTIC

    async def async_press(self) -> None:
        opts = self._hub.options
        host = (opts.get(CONF_MODULE_HOST) or self._hub.server.last_peer_ip or "").strip()
        code = (opts.get(CONF_CMD_CODE) or "").strip()
        if not host or not code:
            raise HomeAssistantError(
                "Renseignez le code et l'IP du module : Appareils et services > Galaxy GD48 > Configurer."
            )
        port = int(opts.get(CONF_CMD_PORT, DEFAULT_CMD_PORT))
        if self._action is None:
            ports = await commander.scan_ports(host)
            _LOGGER.warning("Diagnostic %s : ports TCP ouverts = %s", host, ports or "aucun")
            for p in ports:
                _LOGGER.warning("Diagnostic %s:%s bannière = %s", host, p, await commander.banner(host, p))
            for p in ports:
                if p in commander.SKIP_LOGIN or p == self._hub.server._port:
                    continue
                ok, detail = await commander.read_state(host, p, code)
                _LOGGER.warning("Diagnostic %s:%s lecture état -> %s : %s", host, p, "OK" if ok else "ÉCHEC", detail)
            return
        else:
            ok, detail = await commander.send_action(host, port, code, self._action)
        _LOGGER.warning("Commande %s vers %s:%s -> %s : %s", self._attr_name, host, port, "OK" if ok else "ÉCHEC", detail)
        if not ok:
            raise HomeAssistantError(f"{self._attr_name} : {detail}")
