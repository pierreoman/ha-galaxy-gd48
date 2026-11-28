"""Canal de commande vers le module Ethernet Galaxy (EXPÉRIMENTAL).

Protocole repris de la liaison série documentée par openGalaxy : bloc « remote login » (0x3F, code),
réponse « configuration » (0x40) = accepté / « reject » (0x39) = refusé, puis bloc « control » (0x43)
contenant `SA<groupe>*<action>` (0 arrêt, 1 totale, 2 partielle) ou `SA<groupe>` pour lire l'état.
On ignore si le module Ethernet utilise ce même protocole sur TCP : d'où le mode diagnostic.
"""
from __future__ import annotations

import asyncio
import logging

from .sia_server import (
    ACK_REQUEST, FC_CONFIGURATION, FC_CONTROL, FC_REMOTE_LOGIN, LENGTH_MASK, build_block, compute_parity,
)

_LOGGER = logging.getLogger(__name__)
TIMEOUT = 8

ACTION_OFF, ACTION_TOTAL, ACTION_PARTIAL = 0, 1, 2


async def _read_block(reader: asyncio.StreamReader) -> tuple[int, bytes]:
    header = (await asyncio.wait_for(reader.readexactly(1), TIMEOUT))[0]
    body = await asyncio.wait_for(reader.readexactly((header & LENGTH_MASK) + 2), TIMEOUT)
    fc, data, parity = body[0], body[1:-1], body[-1]
    if parity != compute_parity(header, fc, data):
        _LOGGER.warning("Commande : parité invalide sur la réponse fc=%02X", fc)
    _LOGGER.debug("Commande RX : fc=%02X données=%r", fc, data)
    return fc, data


async def _exchange(host: str, port: int, code: str, command: str) -> tuple[bool, str]:
    """Ouvre une connexion, s'identifie et envoie une commande. Retourne (succès, détail)."""
    try:
        reader, writer = await asyncio.wait_for(asyncio.open_connection(host, port), TIMEOUT)
    except (OSError, asyncio.TimeoutError) as err:
        return False, f"connexion impossible vers {host}:{port} ({err or 'délai dépassé'})"
    try:
        writer.write(build_block(FC_REMOTE_LOGIN, code.encode("ascii"), ack_request=True))
        await writer.drain()
        _LOGGER.debug("Commande TX : login vers %s:%s", host, port)
        fc, data = await _read_block(reader)
        if fc != FC_CONFIGURATION:
            return False, f"login refusé ou réponse inattendue (fc=0x{fc:02X})"
        writer.write(build_block(FC_CONTROL, command.encode("ascii"), ack_request=True))
        await writer.drain()
        _LOGGER.debug("Commande TX : %s", command)
        fc, data = await _read_block(reader)
        return True, f"réponse fc=0x{fc:02X} {data.decode('ascii', errors='replace')!r}"
    except (OSError, asyncio.TimeoutError, asyncio.IncompleteReadError) as err:
        return False, f"échange interrompu ({type(err).__name__} {err})"
    finally:
        writer.close()


async def read_state(host: str, port: int, code: str, group: int = 1) -> tuple[bool, str]:
    """Lecture seule : demande l'état du groupe. Aucune action sur la centrale."""
    return await _exchange(host, port, code, f"SA{group}")


async def send_action(host: str, port: int, code: str, action: int, group: int = 1) -> tuple[bool, str]:
    return await _exchange(host, port, code, f"SA{group}*{action}")
