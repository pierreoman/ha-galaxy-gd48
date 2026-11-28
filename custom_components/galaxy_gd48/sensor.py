"""Capteurs : état de l'alarme et dernier événement."""
from __future__ import annotations

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN, STATES
from .entity import GalaxyEntity


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback) -> None:
    hub = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([GalaxyState(hub), GalaxyLastEvent(hub)])


class GalaxyState(GalaxyEntity, SensorEntity):
    """Arrêt / Totale / Partielle / Intrusion."""

    _attr_name = "Alarme"
    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = STATES
    _attr_icon = "mdi:shield-home"

    def __init__(self, hub) -> None:
        super().__init__(hub)
        self._attr_unique_id = f"{hub.entry.entry_id}_state"

    @property
    def native_value(self) -> str | None:
        return self._hub.panel_state

    @property
    def extra_state_attributes(self) -> dict:
        return dict(self._hub.intrusion_info) if self._hub.intrusion else {}


class GalaxyLastEvent(GalaxyEntity, SensorEntity):
    _attr_name = "Dernier événement"

    def __init__(self, hub) -> None:
        super().__init__(hub)
        self._attr_unique_id = f"{hub.entry.entry_id}_last_event"

    @property
    def native_value(self) -> str | None:
        return self._hub.last_event["name"] if self._hub.last_event else None

    @property
    def extra_state_attributes(self) -> dict:
        return dict(self._hub.last_event or {})
