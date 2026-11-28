"""Concentrateur : reçoit les événements SIA et tient l'état de la centrale."""
from __future__ import annotations

import logging
from datetime import datetime, timedelta
from typing import Any

from homeassistant.components.alarm_control_panel import AlarmControlPanelState
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.dispatcher import async_dispatcher_send

from .const import (
    ARMED_CODES, CONF_ACCOUNT, CONF_ALT_ACK, CONF_PORT, CONNECTIVITY_TIMEOUT_HOURS, DISARMED_CODES,
    DOMAIN, EVENT_GALAXY, FR_NAMES, TRIGGER_CODES, ZONE_ALARM_OFF, ZONE_ALARM_ON, ZONE_BYPASS_OFF, ZONE_BYPASS_ON,
)
from .sia_codes import SIA_EVENT_CODES
from .sia_server import GalaxySiaServer, SiaEvent

_LOGGER = logging.getLogger(__name__)


class GalaxyHub:
    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self.hass = hass
        self.entry = entry
        self.account_filter: str = (entry.data.get(CONF_ACCOUNT) or "").strip()
        self.server = GalaxySiaServer(
            port=entry.data[CONF_PORT],
            on_event=self._on_event,
            on_activity=self._on_activity,
            alt_ack=entry.data.get(CONF_ALT_ACK, False),
        )
        self.last_event: dict[str, Any] | None = None
        self.last_seen: datetime | None = None
        self.panel_state: AlarmControlPanelState | None = None
        self.zone_alarm: dict[int, bool] = {}
        self.zone_bypassed: dict[int, bool] = {}

    @property
    def signal(self) -> str:
        return f"{DOMAIN}_{self.entry.entry_id}_update"

    @property
    def connected(self) -> bool:
        return self.last_seen is not None and datetime.now() - self.last_seen < timedelta(hours=CONNECTIVITY_TIMEOUT_HOURS)

    async def async_start(self) -> None:
        await self.server.start()

    async def async_stop(self) -> None:
        await self.server.stop()

    def _accepted(self, account: str) -> bool:
        return not self.account_filter or account == self.account_filter

    def _on_activity(self, account: str) -> None:
        if self._accepted(account):
            self.last_seen = datetime.now()
            async_dispatcher_send(self.hass, self.signal)

    def _on_event(self, event: SiaEvent) -> None:
        if not self._accepted(event.account):
            _LOGGER.debug("Événement ignoré (compte %s)", event.account)
            return
        self.last_seen = datetime.now()
        name, description = SIA_EVENT_CODES.get(event.code, (event.code, ""))
        data: dict[str, Any] = {
            "account": event.account,
            "code": event.code,
            "name": FR_NAMES.get(event.code, name),
            "description": description,
            "address": event.address,
            "area": event.area,
            "user": event.user,
            "peripheral": event.peripheral,
            "time": event.time,
            "date": event.date,
            "raw": event.raw,
        }
        self.last_event = data

        if event.code in ARMED_CODES:
            self.panel_state = AlarmControlPanelState.ARMED_AWAY
        elif event.code in DISARMED_CODES:
            self.panel_state = AlarmControlPanelState.DISARMED
        elif event.code in TRIGGER_CODES:
            self.panel_state = AlarmControlPanelState.TRIGGERED

        zone = event.address
        if zone is not None:
            if event.code in ZONE_ALARM_ON:
                self.zone_alarm[zone] = True
            elif event.code in ZONE_ALARM_OFF:
                self.zone_alarm[zone] = False
            elif event.code in ZONE_BYPASS_ON:
                self.zone_bypassed[zone] = True
            elif event.code in ZONE_BYPASS_OFF:
                self.zone_bypassed[zone] = False
        if event.code in DISARMED_CODES:
            self.zone_alarm = {z: False for z in self.zone_alarm}

        self.hass.bus.async_fire(EVENT_GALAXY, data)
        async_dispatcher_send(self.hass, self.signal)
