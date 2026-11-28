"""Relais d'observation TCP (diagnostic) : GX Remote -> HA:10001 -> module Galaxy:10001.

Transmet les octets tels quels dans les deux sens et les note dans les logs en hexadécimal, pour
comprendre comment l'application se connecte. Le relais n'envoie rien de lui-même.
"""
from __future__ import annotations

import asyncio
import logging
import time

_LOGGER = logging.getLogger(__name__)
MAX_LOGGED = 512


class GalaxyRelay:
    def __init__(self, listen_port: int, target_host: str, target_port: int) -> None:
        self._listen_port = listen_port
        self._target = (target_host, target_port)
        self._server: asyncio.AbstractServer | None = None
        self._count = 0

    async def start(self) -> None:
        self._server = await asyncio.start_server(self._handle, "0.0.0.0", self._listen_port)
        _LOGGER.warning("Relais d'observation en écoute sur le port %s -> %s:%s", self._listen_port, *self._target)

    async def stop(self) -> None:
        if self._server is not None:
            self._server.close()
            await self._server.wait_closed()
            self._server = None

    async def _pipe(self, tag: str, reader: asyncio.StreamReader, writer: asyncio.StreamWriter, t0: float) -> None:
        """Copie les octets et journalise ; les trames identiques consécutives sont regroupées (x N)."""
        last: bytes | None = None
        repeats = 0

        def flush() -> None:
            if repeats:
                _LOGGER.warning("Relais [%s] %s : (la trame précédente répétée %s fois de plus)", self._count, tag, repeats)

        try:
            while True:
                data = await reader.read(4096)
                if not data:
                    flush()
                    _LOGGER.warning("Relais [%s] %s : fermeture (t+%.2fs)", self._count, tag, time.monotonic() - t0)
                    break
                if data == last:
                    repeats += 1
                else:
                    flush()
                    repeats = 0
                    last = data
                    shown = data[:MAX_LOGGED]
                    _LOGGER.warning(
                        "Relais [%s] %s : %s octets (t+%.2fs) : %s%s", self._count, tag, len(data),
                        time.monotonic() - t0, shown.hex(" "), " ..." if len(data) > MAX_LOGGED else "",
                    )
                writer.write(data)
                await writer.drain()
        except (OSError, asyncio.CancelledError):
            pass
        finally:
            writer.close()

    async def _handle(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        self._count += 1
        peer = writer.get_extra_info("peername")
        t0 = time.monotonic()
        _LOGGER.warning("Relais [%s] : connexion de %s", self._count, peer[0] if peer else "?")
        try:
            up_reader, up_writer = await asyncio.wait_for(asyncio.open_connection(*self._target), 5)
        except (OSError, asyncio.TimeoutError) as err:
            _LOGGER.warning("Relais [%s] : module injoignable %s:%s (%s)", self._count, *self._target, err)
            writer.close()
            return
        tasks = [
            asyncio.create_task(self._pipe("APPLI -> MODULE", reader, up_writer, t0)),
            asyncio.create_task(self._pipe("MODULE -> APPLI", up_reader, writer, t0)),
        ]
        await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
        for t in tasks:
            t.cancel()
        up_writer.close()
        writer.close()
