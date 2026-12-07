"""Canal de commande vers le module Ethernet Galaxy (SIA en clair, port 10005).

Prérequis RSS : chiffrement désactivé, « Adresse IP SIA » = IP de Home Assistant, code distant programmé.
Séquence : bloc « remote login » (0x3F + code) -> réponse « configuration » (0x40) -> bloc « control »
(0x43) `SA*<action>` -> accusé de réception (0x38).
"""
from __future__ import annotations

import asyncio
import logging

from .sia_server import FC_CONFIGURATION, FC_CONTROL, FC_REMOTE_LOGIN, LENGTH_MASK, build_block, compute_parity

_LOGGER = logging.getLogger(__name__)
TIMEOUT = 8
COMMAND_PORT = 10005

ACTION_OFF, ACTION_TOTAL, ACTION_PARTIAL, ACTION_RESET, ACTION_ABORT, ACTION_FORCE = 0, 1, 2, 3, 4, 5


def _log_tx(block: bytes) -> None:
    """Trace d'une trame envoyée ; le code du bloc de connexion (fc 0x3F) est masqué."""
    fc = block[1] if len(block) > 1 else -1
    # VERSION DE TEST 1.0.9 : le code est journalisé EN CLAIR pour vérification. À retirer ensuite.
    _LOGGER.debug("Commande TX (EN CLAIR) : en-tête=%02X fc=%02X données=%r (hex %s) parité=%02X trame complète=%s",
                  block[0], fc, block[2:-1], block[2:-1].hex(), block[-1], block.hex())


async def _read_block(reader: asyncio.StreamReader) -> tuple[int, bytes]:
    header = (await asyncio.wait_for(reader.readexactly(1), TIMEOUT))[0]
    body = await asyncio.wait_for(reader.readexactly((header & LENGTH_MASK) + 2), TIMEOUT)
    fc, data, parity = body[0], body[1:-1], body[-1]
    _LOGGER.debug("Commande RX : en-tête=%02X fc=%02X données=%r (hex %s) parité=%02X", header, fc, data, data.hex(), parity)
    if parity != compute_parity(header, fc, data):
        _LOGGER.warning("Commande : parité invalide sur la réponse fc=%02X", fc)
    return fc, data


async def _exchange(host: str, code: str, command: str) -> tuple[bool, str]:
    """Une connexion : login, puis une commande. Retourne (succès, détail)."""
    try:
        reader, writer = await asyncio.wait_for(asyncio.open_connection(host, COMMAND_PORT), TIMEOUT)
    except (OSError, asyncio.TimeoutError) as err:
        return False, f"connexion impossible vers {host}:{COMMAND_PORT} ({err or 'délai dépassé'})"
    try:
        login = build_block(FC_REMOTE_LOGIN, code.encode("ascii"), ack_request=True)
        _log_tx(login)
        writer.write(login)
        await writer.drain()
        fc, _ = await _read_block(reader)
        if fc != FC_CONFIGURATION:
            _LOGGER.debug("Commande : réponse au login fc=%02X (attendu %02X)", fc, FC_CONFIGURATION)
            return False, "code distant refusé par la centrale"
        control = build_block(FC_CONTROL, command.encode("ascii"), ack_request=True)
        _log_tx(control)
        writer.write(control)
        await writer.drain()
        fc, data = await _read_block(reader)
        text = data.decode("ascii", errors="replace")
        if fc in (0x39, 0x09):
            return False, f"ordre refusé par la centrale ({command})"
        return True, text
    except (OSError, asyncio.TimeoutError, asyncio.IncompleteReadError) as err:
        return False, f"échange interrompu ({type(err).__name__})"
    finally:
        writer.close()


async def send_action(host: str, code: str, action: int) -> tuple[bool, str]:
    """action : 0 arrêt, 1 MES totale, 2 MES partielle, 3 reset, 5 MES forcée (tous les groupes)."""
    return await _exchange(host, code, f"SA*{action}")


async def read_alarm_pending(host: str, code: str) -> tuple[bool, bool]:
    """Lecture seule : (ok, alarme ou reset en attente) pour tous les groupes (SA91)."""
    ok, text = await _exchange(host, code, "SA91")
    if not ok:
        return False, False
    return True, any(c in "12" for c in text.partition("*")[2][:32])


async def stop_and_acknowledge(host: str, code: str) -> tuple[bool, str]:
    """Arrêt : met hors service, puis acquitte (reset) si une alarme est en attente."""
    ok, detail = await send_action(host, code, ACTION_OFF)
    if not ok:
        return False, detail
    await asyncio.sleep(2)
    ok, pending = await read_alarm_pending(host, code)
    if ok and pending:
        await asyncio.sleep(2)
        ok, detail = await send_action(host, code, ACTION_RESET)
        if not ok:
            return False, f"arrêt effectué, mais l'acquittement a échoué ({detail})"
    return True, "arrêt effectué"
