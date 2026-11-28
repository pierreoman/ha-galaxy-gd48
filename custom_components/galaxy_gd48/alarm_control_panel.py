"""Panneau d'alarme (lecture seule dans cette version)."""
from __future__ import annotations

from homeassistant.components.alarm_control_panel import (
    AlarmControlPanelEntity, AlarmControlPanelEntityFeature, AlarmControlPanelState,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN
from .entity import GalaxyEntity


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback) -> None:
    async_add_entities([GalaxyPanel(hass.data[DOMAIN][entry.entry_id])])


class GalaxyPanel(GalaxyEntity, AlarmControlPanelEntity):
    _attr_name = "Alarme"
    _attr_supported_features = AlarmControlPanelEntityFeature(0)  # lecture seule (v0.2)
    _attr_code_arm_required = False

    def __init__(self, hub) -> None:
        super().__init__(hub)
        self._attr_unique_id = f"{hub.entry.entry_id}_panel"

    @property
    def alarm_state(self) -> AlarmControlPanelState | None:
        return self._hub.panel_state

    @property
    def extra_state_attributes(self) -> dict:
        return {"dernier_evenement": self._hub.last_event}
