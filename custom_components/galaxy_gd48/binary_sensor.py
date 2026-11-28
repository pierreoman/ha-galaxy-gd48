"""Capteurs binaires : communication avec la centrale et alarme par zone."""
from __future__ import annotations

from homeassistant.components.binary_sensor import BinarySensorDeviceClass, BinarySensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import CONF_ZONE_FIRST, CONF_ZONE_LAST, DOMAIN
from .entity import GalaxyEntity


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback) -> None:
    hub = hass.data[DOMAIN][entry.entry_id]
    entities: list[BinarySensorEntity] = [GalaxyLink(hub)]
    for zone in range(entry.data[CONF_ZONE_FIRST], entry.data[CONF_ZONE_LAST] + 1):
        entities.append(GalaxyZone(hub, zone))
    async_add_entities(entities)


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


class GalaxyZone(GalaxyEntity, BinarySensorEntity):
    _attr_device_class = BinarySensorDeviceClass.SAFETY

    def __init__(self, hub, zone: int) -> None:
        super().__init__(hub)
        self._zone = zone
        self._attr_name = f"Zone {zone} alarme"
        self._attr_unique_id = f"{hub.entry.entry_id}_zone_{zone}"

    @property
    def is_on(self) -> bool | None:
        return self._hub.zone_alarm.get(self._zone)

    @property
    def extra_state_attributes(self) -> dict:
        return {"zone": self._zone, "exclue": self._hub.zone_bypassed.get(self._zone, False)}
