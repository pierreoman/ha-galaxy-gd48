"""Tests du récepteur SIA DC-03 (sans Home Assistant) : python3 tests/test_sia_server.py"""
import asyncio
import importlib.util
import pathlib
import sys

path = pathlib.Path(__file__).parent.parent / "custom_components" / "galaxy_gd48" / "sia_server.py"
spec = importlib.util.spec_from_file_location("sia_server", path)
mod = importlib.util.module_from_spec(spec)
sys.modules["sia_server"] = mod
spec.loader.exec_module(mod)


async def main() -> None:
    events, activity = [], []
    server = mod.GalaxySiaServer(port=15432, on_event=events.append, on_activity=activity.append, host="127.0.0.1")
    await server.start()
    reader, writer = await asyncio.open_connection("127.0.0.1", 15432)

    frame = mod.build_block(mod.FC_ACCOUNT_ID, b"010357", ack_request=True)
    assert frame[:8] == b"F#010357", frame  # trame réelle vue dans les logs HA
    writer.write(frame)
    assert await asyncio.wait_for(reader.readexactly(3), 2) == bytes([0x00, 0x38, 0xC7])
    assert activity == ["010357"]

    writer.write(mod.build_block(mod.FC_NEW_EVENT, b"ti13:20/id12/ri1/BA1002", ack_request=True))
    assert await asyncio.wait_for(reader.readexactly(3), 2) == bytes([0x00, 0x38, 0xC7])
    ev = events[-1]
    assert (ev.account, ev.code, ev.address, ev.time, ev.user, ev.area) == ("010357", "BA", 1002, "13:20", 12, 1), ev

    writer.write(mod.build_block(mod.FC_NEW_EVENT, b"id5/ri2/CL2", ack_request=True))
    await asyncio.wait_for(reader.readexactly(3), 2)
    assert events[-1].code == "CL" and events[-1].user == 5

    writer.write(mod.build_block(mod.FC_NEW_EVENT, b"OP1", ack_request=False))
    await asyncio.sleep(0.2)
    assert events[-1].code == "OP"

    n = len(events)
    bad = bytearray(mod.build_block(mod.FC_NEW_EVENT, b"BA1003", ack_request=True))
    bad[-1] ^= 0x01
    writer.write(bytes(bad))
    assert await asyncio.wait_for(reader.readexactly(3), 2) == bytes([0x00, 0x39, 0xC6])
    assert len(events) == n

    writer.write(mod.build_block(mod.FC_NEW_EVENT, b"ti14:00/BB1010/BB1011", ack_request=True))
    await asyncio.wait_for(reader.readexactly(3), 2)
    assert [e.address for e in events[-2:]] == [1010, 1011]

    writer.close()
    await server.stop()
    print("OK : tous les tests passent")


asyncio.run(main())
