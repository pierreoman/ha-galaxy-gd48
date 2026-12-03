"""Intégration Home Assistant pour la centrale Honeywell Galaxy GD48 (SIA DC-03 sur TCP)."""
from __future__ import annotations

import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryNotReady

from .const import DOMAIN
from .hub import GalaxyHub

_LOGGER = logging.getLogger(__name__)
PLATFORMS = ["alarm_control_panel", "button", "sensor"]


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    hub = GalaxyHub(hass, entry)
    try:
        await hub.async_start()
    except OSError as err:
        raise ConfigEntryNotReady(f"Impossible d'ouvrir le port SIA : {err}") from err
    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = hub
    entry.async_on_unload(entry.add_update_listener(_options_updated))
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    unloaded = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unloaded:
        hub: GalaxyHub = hass.data[DOMAIN].pop(entry.entry_id)
        await hub.async_stop()
    return unloaded


async def _options_updated(hass: HomeAssistant, entry: ConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)
