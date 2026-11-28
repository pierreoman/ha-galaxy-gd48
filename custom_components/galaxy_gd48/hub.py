"""Concentrateur : reçoit les événements SIA et tient l'état de la centrale."""
from __future__ import annotations

import logging
from datetime import datetime, timedelta
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.dispatcher import async_dispatcher_send

from .const import (
    ARMED_PARTIAL_CODES, ARMED_TOTAL_CODES, CONF_ACCOUNT, CONF_ALT_ACK, CONF_COMM_TIMEOUT, CONF_PORT,
    CONF_CMD_PORT, CONF_MODULE_HOST, CONF_RELAY, DEFAULT_CMD_PORT, RELAY_PORT,
    DEFAULT_COMM_TIMEOUT_MIN, STATE_INTRUSION, STATE_OFF, STATE_PARTIAL, STATE_TOTAL,
    DISARMED_CODES, DOMAIN, EVENT_GALAXY, EVENT_GALAXY_TEXT, FR_NAMES, INTRUSION_OFF, INTRUSION_ON,
)
from .relay import GalaxyRelay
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
            on_text=self._on_text,
            alt_ack=entry.data.get(CONF_ALT_ACK, False),
        )
        self.last_event: dict[str, Any] | None = None
        self.last_seen: datetime | None = None
        self.arm_state: str | None = None
        self.intrusion: bool = False
        self.intrusion_info: dict[str, Any] = {}

    @property
    def signal(self) -> str:
        return f"{DOMAIN}_{self.entry.entry_id}_update"

    @property
    def panel_state(self) -> str | None:
        return STATE_INTRUSION if self.intrusion else self.arm_state

    @property
    def options(self) -> dict:
        return {**self.entry.data, **self.entry.options}

    @property
    def connected(self) -> bool:
        return self.last_seen is not None and datetime.now() - self.last_seen < timedelta(
            minutes=self.options.get(CONF_COMM_TIMEOUT, DEFAULT_COMM_TIMEOUT_MIN)
        )

    async def async_start(self) -> None:
        await self.server.start()
        self.relay: GalaxyRelay | None = None
        opts = self.options
        host = (opts.get(CONF_MODULE_HOST) or "").strip()
        if opts.get(CONF_RELAY):
            if not host:
                _LOGGER.warning("Relais d'observation non démarré : renseignez l'IP du module dans Configurer")
            else:
                self.relay = GalaxyRelay(RELAY_PORT, host, RELAY_PORT)
                try:
                    await self.relay.start()
                except OSError as err:
                    _LOGGER.warning("Relais d'observation impossible sur le port %s : %s", RELAY_PORT, err)
                    self.relay = None

    async def async_stop(self) -> None:
        if getattr(self, "relay", None):
            await self.relay.stop()
        await self.server.stop()

    def refresh(self) -> None:
        async_dispatcher_send(self.hass, self.signal)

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
            "user": event.user,
            "time": event.time,
            "raw": event.raw,
            "texte": None,
            "nom": None,
        }
        self.last_event = data

        if event.code in ARMED_TOTAL_CODES:
            self.arm_state = STATE_TOTAL
        elif event.code in ARMED_PARTIAL_CODES:
            self.arm_state = STATE_PARTIAL
        elif event.code in DISARMED_CODES:
            self.arm_state = STATE_OFF

        if event.code in INTRUSION_ON:
            self.intrusion = True
            self.intrusion_info = {"code": event.code, "zone": event.address, "heure": event.time, "nom": None}
        elif event.code in INTRUSION_OFF:
            self.intrusion = False

        self.hass.bus.async_fire(EVENT_GALAXY, data)
        async_dispatcher_send(self.hass, self.signal)

    def _on_text(self, account: str, text: dict) -> None:
        """Le bloc texte suit l'événement : il porte le libellé (nom de zone, utilisateur...)."""
        if not self._accepted(account) or self.last_event is None:
            return
        self.last_event["texte"] = text["raw"].strip()
        self.last_event["nom"] = text["name"] or None
        self.last_event["type"] = text["type"] or None
        if self.intrusion and self.intrusion_info.get("nom") is None and not text["restore"]:
            self.intrusion_info["nom"] = text["name"] or None
        self.hass.bus.async_fire(EVENT_GALAXY_TEXT, {"account": account, **text, "event": self.last_event["code"]})
        async_dispatcher_send(self.hass, self.signal)
