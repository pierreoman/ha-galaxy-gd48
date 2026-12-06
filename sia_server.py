"""Récepteur SIA DC-03 (blocs binaires) pour le module Ethernet Honeywell Galaxy.

Format d'un bloc (identique à la liaison RS232, d'après le projet openGalaxy) :
    octet 0 : en-tête  = longueur des données (bits 0-5) | 0x40 demande d'ACK | 0x80 voie retour
    octet 1 : code fonction (ex. 0x23 '#' = identifiant de compte, 0x4E 'N' = nouvel événement)
    octets  : données ASCII
    dernier : parité = 0xFF XOR en-tête XOR code fonction XOR toutes les données

Un bloc ACK est : 00 38 C7.  Un bloc REJECT est : 00 39 C6.
Ce module n'utilise PAS Home Assistant : il peut être testé seul.
"""
from __future__ import annotations

import asyncio
import logging
import re
from dataclasses import dataclass, field
from datetime import datetime
from typing import Callable

_LOGGER = logging.getLogger(__name__)

ACK_REQUEST = 0x40
REVERSE_CHANNEL = 0x80
LENGTH_MASK = 0x3F

FC_END_OF_DATA = 0x30
FC_WAIT = 0x31
FC_ABORT = 0x32
FC_ACK_STANDBY = 0x36
FC_ACK_DISCONNECT = 0x37
FC_ACK = 0x38
FC_ALT_ACK = 0x08
FC_REJECT = 0x39
FC_ALT_REJECT = 0x09
FC_REMOTE_LOGIN = 0x3F
FC_CONFIGURATION = 0x40
FC_ASCII = 0x41
FC_CONTROL = 0x43
FC_ENVIRONMENTAL = 0x45
FC_NEW_EVENT = 0x4E
FC_OLD_EVENT = 0x4F
FC_PROGRAM = 0x50
FC_EXTENDED = 0x58
FC_ACCOUNT_ID = 0x23
FC_ORIGIN_ID = 0x26

NO_ACK_FOR = {FC_ACK, FC_ALT_ACK, FC_REJECT, FC_ALT_REJECT, FC_CONFIGURATION, FC_CONTROL, FC_EXTENDED}

MODIFIERS = {"da", "ti", "id", "ri", "pi", "ai", "ph", "lv", "va", "pt", "rg", "ss"}
_EVENT_RE = re.compile(r"^([A-Z]{2})(\d*)(?:\*(\d+)([A-Za-z]{0,2}))?$")


def compute_parity(header: int, function_code: int, data: bytes) -> int:
    parity = 0xFF ^ header ^ function_code
    for byte in data:
        parity ^= byte
    return parity


def build_block(function_code: int, data: bytes = b"", ack_request: bool = False) -> bytes:
    header = len(data) | (ACK_REQUEST if ack_request else 0)
    return bytes([header, function_code]) + data + bytes([compute_parity(header, function_code, data)])


@dataclass
class SiaEvent:
    """Un événement SIA décodé."""

    account: str
    code: str
    address: int | None = None
    units: int | None = None
    time: str | None = None
    date: str | None = None
    user: int | None = None
    area: int | None = None
    peripheral: int | None = None
    modifiers: dict[str, str] = field(default_factory=dict)
    raw: str = ""
    received: datetime = field(default_factory=datetime.now)


def _to_int(value: str | None) -> int | None:
    try:
        return int(value) if value not in (None, "") else None
    except ValueError:
        return None


def parse_packets(account: str, text: str) -> list[SiaEvent]:
    """Décode le contenu ASCII d'un bloc 'N'/'O' en événements (paquets séparés par '/')."""
    events: list[SiaEvent] = []
    modifiers: dict[str, str] = {}
    for token in text.split("/"):
        token = token.strip()
        if len(token) < 2:
            continue
        if token[:2] in MODIFIERS:
            modifiers[token[:2]] = token[2:]
            continue
        match = _EVENT_RE.match(token)
        if not match:
            _LOGGER.debug("Paquet SIA non reconnu : %r", token)
            continue
        code, address, units, _unit_type = match.groups()
        events.append(
            SiaEvent(
                account=account,
                code=code,
                address=_to_int(address),
                units=_to_int(units),
                time=modifiers.get("ti"),
                date=modifiers.get("da"),
                user=_to_int(modifiers.get("id")),
                area=_to_int(modifiers.get("ri")),
                peripheral=_to_int(modifiers.get("pi")),
                modifiers=dict(modifiers),
                raw=text,
            )
        )
    return events


def parse_ascii(text: str) -> dict:
    """Décode un bloc texte Galaxy : 1 caractère de préfixe ('+' début, '-' fin, ' ' simple),
    10 caractères de type (ex. 'MIXTE     ', 'MES PART. ', 'EXCL.FORC'), puis le nom (zone, utilisateur...)."""
    prefix = text[:1]
    return {
        "prefix": prefix,
        "type": text[1:11].strip(),
        "name": text[11:].strip(),
        "restore": prefix == "-",
        "raw": text,
    }


class _Session:
    def __init__(self) -> None:
        self.account: str = "inconnu"
        self.sia_level: int | None = None


class GalaxySiaServer:
    """Serveur TCP qui reçoit les blocs SIA d'un module Ethernet Galaxy et les acquitte."""

    def __init__(
        self,
        port: int,
        on_event: Callable[[SiaEvent], None],
        on_activity: Callable[[str], None] | None = None,
        on_text: Callable[[str, dict], None] | None = None,
        host: str = "0.0.0.0",
        alt_ack: bool = False,
    ) -> None:
        self._host = host
        self._port = port
        self._on_event = on_event
        self._on_activity = on_activity
        self._on_text = on_text
        self._alt_ack = alt_ack
        self._server: asyncio.AbstractServer | None = None
        self._writers: set[asyncio.StreamWriter] = set()
        self.last_peer_ip: str | None = None

    async def start(self) -> None:
        self._server = await asyncio.start_server(self._handle, self._host, self._port)
        _LOGGER.info("Récepteur SIA Galaxy en écoute sur %s:%s", self._host, self._port)

    async def stop(self) -> None:
        if self._server is not None:
            self._server.close()
            for writer in list(self._writers):
                writer.close()
            await self._server.wait_closed()
            self._server = None

    def _ack(self) -> bytes:
        return build_block(FC_ALT_ACK if self._alt_ack else FC_ACK)

    def _reject(self) -> bytes:
        return build_block(FC_ALT_REJECT if self._alt_ack else FC_REJECT)

    async def _handle(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        peer = writer.get_extra_info("peername")
        _LOGGER.debug("Connexion SIA depuis %s", peer)
        if peer:
            self.last_peer_ip = peer[0]
        self._writers.add(writer)
        session = _Session()
        try:
            while True:
                header = (await reader.readexactly(1))[0]
                length = header & LENGTH_MASK
                body = await reader.readexactly(length + 2)
                function_code, data, parity = body[0], body[1:-1], body[-1]
                _LOGGER.debug(
                    "RX bloc : en-tête=%02X fc=%02X (%r) données=%r parité=%02X",
                    header, function_code, chr(function_code), data, parity,
                )
                valid = parity == compute_parity(header, function_code, data)
                wants_ack = bool(header & ACK_REQUEST) and function_code not in NO_ACK_FOR
                if not valid:
                    _LOGGER.warning(
                        "Parité invalide (attendue %02X, reçue %02X) pour le bloc fc=%02X",
                        compute_parity(header, function_code, data), parity, function_code,
                    )
                    if wants_ack:
                        writer.write(self._reject())
                        await writer.drain()
                    continue
                try:
                    self._process_block(session, function_code, data)
                except Exception:  # noqa: BLE001
                    _LOGGER.exception("Erreur de traitement du bloc fc=%02X données=%r", function_code, data)
                if wants_ack:
                    writer.write(self._ack())
                    await writer.drain()
                    _LOGGER.debug("TX ACK")
        except (asyncio.IncompleteReadError, ConnectionResetError, BrokenPipeError):
            _LOGGER.debug("Connexion SIA fermée (%s)", peer)
        finally:
            self._writers.discard(writer)
            writer.close()

    def _process_block(self, session: _Session, function_code: int, data: bytes) -> None:
        text = data.decode("ascii", errors="replace")
        if function_code == FC_ACCOUNT_ID:
            session.account = text.strip()
            if self._on_activity:
                self._on_activity(session.account)
        elif function_code in (FC_NEW_EVENT, FC_OLD_EVENT):
            for event in parse_packets(session.account, text):
                _LOGGER.debug("Événement SIA : %s", event)
                self._on_event(event)
        elif function_code == FC_ASCII:
            if self._on_text:
                self._on_text(session.account, parse_ascii(text))
        elif function_code == FC_CONFIGURATION:
            match = re.search(r"AL(\d)", text)
            if match:
                session.sia_level = int(match.group(1))
            _LOGGER.debug("Bloc de configuration SIA : %r", text)
        else:
            _LOGGER.debug("Bloc SIA non traité fc=%02X données=%r", function_code, text)
