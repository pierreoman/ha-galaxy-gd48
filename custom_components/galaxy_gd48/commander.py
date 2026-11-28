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
    ACK_REQUEST, FC_CONFIGURATION, FC_CONTROL, FC_EXTENDED, FC_REMOTE_LOGIN, LENGTH_MASK, build_block, compute_parity,
)

_LOGGER = logging.getLogger(__name__)
TIMEOUT = 8

ACTION_OFF, ACTION_TOTAL, ACTION_PARTIAL, ACTION_RESET, ACTION_ABORT, ACTION_FORCE = 0, 1, 2, 3, 4, 5


async def _read_block(reader: asyncio.StreamReader) -> tuple[int, bytes]:
    header = (await asyncio.wait_for(reader.readexactly(1), TIMEOUT))[0]
    body = await asyncio.wait_for(reader.readexactly((header & LENGTH_MASK) + 2), TIMEOUT)
    fc, data, parity = body[0], body[1:-1], body[-1]
    if parity != compute_parity(header, fc, data):
        _LOGGER.warning("Commande : parité invalide sur la réponse fc=%02X", fc)
    _LOGGER.debug("Commande RX : fc=%02X données=%r", fc, data)
    return fc, data


async def _exchange(host: str, port: int, code: str, command: str, fc_cmd: int = FC_CONTROL) -> tuple[bool, str]:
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
        writer.write(build_block(fc_cmd, command.encode("ascii"), ack_request=True))
        await writer.drain()
        _LOGGER.debug("Commande TX : %s", command)
        fc, data = await _read_block(reader)
        return True, f"réponse fc=0x{fc:02X} {data.decode('ascii', errors='replace')!r} (hex: {data.hex(' ')})"
    except (OSError, asyncio.TimeoutError, asyncio.IncompleteReadError) as err:
        return False, f"échange interrompu ({type(err).__name__} {err})"
    finally:
        writer.close()


COMMAND_PORT = 10005  # confirmé : login accepté (réponse « configuration ») une fois le chiffrement désactivé


async def read_state(host: str, port: int, code: str, group: int = 0) -> tuple[bool, str]:
    """Lecture seule : état d'un groupe (0 = tous). Aucune action sur la centrale."""
    return await _exchange(host, port, code, "SA" if group == 0 else f"SA{group}")


async def send_action(host: str, port: int, code: str, action: int, group: int = 0) -> tuple[bool, str]:
    """action : 0 arrêt, 1 MES totale, 2 MES partielle. group 0 = tous les groupes."""
    return await _exchange(host, port, code, f"SA*{action}" if group == 0 else f"SA{group}*{action}")


SCAN_RANGES = [range(1, 1101), range(2000, 2101), range(3000, 3101), range(4000, 4101), range(5000, 5101),
               range(8000, 8101), range(10000, 10101), range(20000, 20101), range(30000, 30101), range(50000, 50101)]
SKIP_LOGIN = {21, 22, 23, 25, 53, 80, 110, 143, 443, 8080}


async def _probe(host: str, port: int, sem: asyncio.Semaphore) -> int | None:
    async with sem:
        try:
            _, writer = await asyncio.wait_for(asyncio.open_connection(host, port), 0.8)
        except (OSError, asyncio.TimeoutError):
            return None
        writer.close()
        return port


async def scan_ports(host: str) -> list[int]:
    """Recherche les ports TCP ouverts du module (lecture seule, uniquement sur l'IP du module)."""
    sem = asyncio.Semaphore(150)
    ports = [p for r in SCAN_RANGES for p in r]
    found = await asyncio.gather(*(_probe(host, p, sem) for p in ports))
    return sorted(p for p in found if p)


async def banner(host: str, port: int) -> str:
    try:
        reader, writer = await asyncio.wait_for(asyncio.open_connection(host, port), 2)
    except (OSError, asyncio.TimeoutError):
        return "?"
    try:
        data = await asyncio.wait_for(reader.read(64), 1.5)
        return repr(data)
    except (OSError, asyncio.TimeoutError):
        return "(silencieux)"
    finally:
        writer.close()


async def raw_probe(host: str, port: int, code: str, variant: str = "A", account: str = "010357") -> str:
    """Diagnostic : octets bruts reçus spontanément puis après un bloc de login SIA (en hexadécimal)."""
    try:
        reader, writer = await asyncio.wait_for(asyncio.open_connection(host, port), 3)
    except (OSError, asyncio.TimeoutError) as err:
        return f"connexion impossible ({err})"
    out = []
    try:
        async def grab(delay: float) -> bytes:
            buf = b""
            try:
                while len(buf) < 256:
                    chunk = await asyncio.wait_for(reader.read(256), delay)
                    if not chunk:
                        out.append("(connexion fermée par le module)")
                        break
                    buf += chunk
            except asyncio.TimeoutError:
                pass
            return buf

        first = await grab(2)
        out.append(f"spontané={first.hex(' ') or 'rien'}")
        if "fermée" not in "".join(out):
            frames = []
            if variant == "B":      # login sans demande d'acquittement
                frames.append(build_block(FC_REMOTE_LOGIN, code.encode("ascii"), ack_request=False))
            elif variant == "C":    # numéro de compte d'abord, puis login
                frames.append(build_block(0x23, account.encode("ascii"), ack_request=True))
                frames.append(build_block(FC_REMOTE_LOGIN, code.encode("ascii"), ack_request=True))
            else:
                frames.append(build_block(FC_REMOTE_LOGIN, code.encode("ascii"), ack_request=True))
            for tx in frames:
                writer.write(tx)
                await writer.drain()
                shown = tx.hex(" ") if len(code) == 0 else f"entête={tx[0]:02x} fc={tx[1]:02x} longueur_données={len(tx) - 3}"
                out.append(f"envoyé[{variant}] {shown}")
                out.append(f"réponse={(await grab(3)).hex(' ') or 'rien'}")
        return " | ".join(out)
    except OSError as err:
        return " | ".join(out + [f"erreur {err}"])
    finally:
        writer.close()


async def read_alarm(host: str, port: int, code: str) -> tuple[bool, str, bool]:
    """Lecture seule : état d'alarme des groupes (SA91). Retourne (ok, détail, alarme_ou_reset_requis)."""
    ok, detail = await _exchange(host, port, code, "SA91")
    pending = False
    if ok:
        part = detail.split("'")[1] if "'" in detail else ""
        pending = any(c in "12" for c in part.partition("*")[2][:32])
    return ok, detail, pending


async def read_zones(host: str, port: int, code: str) -> tuple[bool, str]:
    """Lecture seule : état brut des zones (ZS1, bloc étendu). Sert à repérer les zones ouvertes."""
    return await _exchange(host, port, code, "ZS1", fc_cmd=FC_EXTENDED)


async def stop_and_acknowledge(host: str, port: int, code: str, group: int = 0) -> tuple[bool, str]:
    """Arrêt : met hors service, puis acquitte (reset) si une alarme est en attente."""
    log = []
    ok, detail = await send_action(host, port, code, ACTION_OFF, group)
    log.append(f"arrêt : {detail}")
    if not ok:
        return False, " | ".join(log)
    await asyncio.sleep(2)
    ok, detail, pending = await read_alarm(host, port, code)
    log.append(f"alarme : {detail}")
    if ok and pending:
        await asyncio.sleep(2)
        ok2, detail2 = await send_action(host, port, code, ACTION_RESET, group)
        log.append(f"reset : {detail2}")
        await asyncio.sleep(2)
        _, detail3, still = await read_alarm(host, port, code)
        log.append(f"alarme après reset : {detail3}")
        if not ok2:
            return False, " | ".join(log)
    return True, " | ".join(log)
