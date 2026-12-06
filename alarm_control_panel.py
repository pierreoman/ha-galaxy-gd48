"""Clavier (optionnel) : MES Forcée et Arrêt avec code. Désactivable depuis la fiche de l'entité."""
from __future__ import annotations

import logging

from homeassistant.components.alarm_control_panel import (
    AlarmControlPanelEntity, AlarmControlPanelEntityFeature, AlarmControlPanelState, CodeFormat,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import commander
from .const import CONF_CMD_CODE, CONF_KEYPAD_CODE, CONF_MODULE_HOST, DOMAIN, STATE_INTRUSION, STATE_OFF, STATE_PARTIAL, STATE_TOTAL
from .entity import GalaxyEntity

_LOGGER = logging.getLogger(__name__)

_MAP = {
    STATE_OFF: AlarmControlPanelState.DISARMED,
    STATE_TOTAL: AlarmControlPanelState.ARMED_AWAY,
    STATE_PARTIAL: AlarmControlPanelState.ARMED_HOME,
    STATE_INTRUSION: AlarmControlPanelState.TRIGGERED,
}


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback) -> None:
    async_add_entities([GalaxyKeypad(hass.data[DOMAIN][entry.entry_id])])


class GalaxyKeypad(GalaxyEntity, AlarmControlPanelEntity):
    _attr_name = "Clavier"
    _attr_supported_features = AlarmControlPanelEntityFeature.ARM_AWAY
    _attr_code_arm_required = False

    def __init__(self, hub) -> None:
        super().__init__(hub)
        self._attr_unique_id = f"{hub.entry.entry_id}_keypad"

    @property
    def code_format(self) -> CodeFormat | None:
        return CodeFormat.NUMBER if self._hub.options.get(CONF_KEYPAD_CODE) else None

    @property
    def icon(self) -> str:
        return {
            STATE_OFF: "mdi:shield-off-outline",
            STATE_TOTAL: "mdi:shield-home-outline",
            STATE_PARTIAL: "mdi:shield-moon-outline",
            STATE_INTRUSION: "mdi:alarm-bell",
        }.get(self._hub.panel_state, "mdi:shield-alert-outline")

    @property
    def alarm_state(self) -> AlarmControlPanelState | None:
        return _MAP.get(self._hub.panel_state)

    async def _run(self, action: int, stop: bool = False) -> None:
        opts = self._hub.options
        host = (opts.get(CONF_MODULE_HOST) or self._hub.server.last_peer_ip or "").strip()
        code = (opts.get(CONF_CMD_CODE) or "").strip()
        if not host or not code:
            raise HomeAssistantError("Renseignez l'IP du module et le code distant dans les options.")
        if stop:
            ok, detail = await commander.stop_and_acknowledge(host, code)
        else:
            ok, detail = await commander.send_action(host, code, action)
        if not ok:
            _LOGGER.warning("Clavier : échec (%s)", detail)
            raise HomeAssistantError(detail)
        _LOGGER.info("Clavier : commande envoyée")

    async def async_alarm_disarm(self, code: str | None = None) -> None:
        expected = (self._hub.options.get(CONF_KEYPAD_CODE) or "").strip()
        if expected and (code or "").strip() != expected:
            raise HomeAssistantError("Code incorrect")
        await self._run(commander.ACTION_OFF, stop=True)

    async def async_alarm_arm_away(self, code: str | None = None) -> None:
        # « Armer » = MES Forcée (SA*5), sans code
        await self._run(commander.ACTION_FORCE)
