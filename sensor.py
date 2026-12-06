"""Capteurs : Alarme, Test cyclique, Dernière intrusion, Dernier événement."""
from __future__ import annotations

from datetime import timedelta

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.event import async_track_time_interval
from homeassistant.helpers.restore_state import RestoreEntity
from homeassistant.util import dt as dt_util

from .const import CYCLIC_FAULT, CYCLIC_OK, DOMAIN, STATE_INTRUSION, STATE_OFF, STATE_PARTIAL, STATE_TOTAL, STATES
from .entity import GalaxyEntity


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback) -> None:
    hub = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([GalaxyState(hub), GalaxyCyclicTest(hub), GalaxyLastIntrusion(hub), GalaxyLastEvent(hub)])


class GalaxyState(GalaxyEntity, SensorEntity):
    """Arrêt / Totale / Partielle / Intrusion."""

    _attr_name = "Alarme"
    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = STATES
    _ICONS = {
        STATE_OFF: "mdi:shield-off-outline",
        STATE_TOTAL: "mdi:shield-home-outline",
        STATE_PARTIAL: "mdi:shield-moon-outline",
        STATE_INTRUSION: "mdi:alarm-bell",
    }

    def __init__(self, hub) -> None:
        super().__init__(hub)
        self._attr_unique_id = f"{hub.entry.entry_id}_state"

    @property
    def native_value(self) -> str | None:
        return self._hub.panel_state

    @property
    def icon(self) -> str:
        return self._ICONS.get(self._hub.panel_state, "mdi:shield-alert-outline")

    @property
    def extra_state_attributes(self) -> dict:
        return dict(self._hub.intrusion_info) if self._hub.intrusion else {}


class GalaxyCyclicTest(GalaxyEntity, SensorEntity):
    """OK tant qu'un message de la centrale est arrivé dans le délai (le test cyclique en envoie un régulièrement)."""

    _attr_name = "Test cyclique"
    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = [CYCLIC_OK, CYCLIC_FAULT]

    @property
    def icon(self) -> str:
        return "mdi:timer-check-outline" if self._hub.connected else "mdi:timer-alert-outline"

    def __init__(self, hub) -> None:
        super().__init__(hub)
        self._attr_unique_id = f"{hub.entry.entry_id}_cyclic"

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        # le passage en « Défaut » arrive avec le temps, sans événement : on réévalue chaque minute
        @callback
        def _tick(_now) -> None:
            self.async_write_ha_state()

        self.async_on_remove(async_track_time_interval(self.hass, _tick, timedelta(minutes=1)))

    @property
    def native_value(self) -> str:
        return CYCLIC_OK if self._hub.connected else CYCLIC_FAULT

    @property
    def extra_state_attributes(self) -> dict:
        seen = self._hub.last_seen
        return {"derniere_reception": seen.isoformat() if seen else None}


class GalaxyLastIntrusion(GalaxyEntity, RestoreEntity, SensorEntity):
    """Dernière zone ayant déclenché une intrusion, avec date et heure (conservée après redémarrage)."""

    _attr_name = "Dernière intrusion"
    _attr_icon = "mdi:alarm-light-outline"

    def __init__(self, hub) -> None:
        super().__init__(hub)
        self._attr_unique_id = f"{hub.entry.entry_id}_last_intrusion"

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        last = await self.async_get_last_state()
        if last is not None and self._hub.last_intrusion is None and last.attributes.get("date_heure"):
            self._hub.last_intrusion = {
                "zone": last.attributes.get("zone"),
                "nom": last.attributes.get("nom"),
                "code": last.attributes.get("code"),
                "date_heure": last.attributes.get("date_heure"),
            }

    @property
    def native_value(self) -> str | None:
        info = self._hub.last_intrusion
        if not info:
            return "Aucune"
        zone = f"Zone {info['zone']}" if info.get("zone") else "Zone inconnue"
        if info.get("nom"):
            zone += f" {info['nom']}"
        when = dt_util.parse_datetime(info["date_heure"]) if info.get("date_heure") else None
        if when is not None:
            zone += f" - {dt_util.as_local(when).strftime('%d/%m/%Y %H:%M')}"
        return zone

    @property
    def extra_state_attributes(self) -> dict:
        return dict(self._hub.last_intrusion or {})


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
