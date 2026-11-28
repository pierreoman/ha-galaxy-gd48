"""Capteurs binaires : communication avec la centrale et alarme intrusion."""
from __future__ import annotations

from homeassistant.components.binary_sensor import BinarySensorDeviceClass, BinarySensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN
from .entity import GalaxyEntity


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback) -> None:
    hub = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([GalaxyLink(hub), GalaxyIntrusion(hub)])


class GalaxyLink(GalaxyEntity, BinarySensorEntity):
    _attr_name = "Communication"
    _attr_device_class = BinarySensorDeviceClass.CONNECTIVITY

    def __init__(self, hub) -> None:
        super().__init__(hub)
        self._attr_unique_id = f"{hub.entry.entry_id}_link"

    @property
    def is_on(self) -> bool:
        return self._hub.connected

    @property
    def extra_state_attributes(self) -> dict:
        return {"derniere_reception": self._hub.last_seen.isoformat() if self._hub.last_seen else None}


class GalaxyIntrusion(GalaxyEntity, BinarySensorEntity):
    _attr_name = "Alarme intrusion"
    _attr_device_class = BinarySensorDeviceClass.SAFETY

    def __init__(self, hub) -> None:
        super().__init__(hub)
        self._attr_unique_id = f"{hub.entry.entry_id}_intrusion"

    @property
    def is_on(self) -> bool:
        return self._hub.intrusion

    @property
    def extra_state_attributes(self) -> dict:
        return dict(self._hub.intrusion_info) if self._hub.intrusion else {}
