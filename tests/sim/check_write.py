"""Offline test of FC6 writing + writes.py range logic against a fake server."""
import asyncio, importlib.util, struct, sys, types
PKG = sys.argv[1]
pkg = types.ModuleType("iglu"); pkg.__path__ = [PKG]; sys.modules["iglu"] = pkg
for n in ("const", "modbus", "writes"):
    sp = importlib.util.spec_from_file_location(f"iglu.{n}", f"{PKG}/{n}.py")
    m = importlib.util.module_from_spec(sp); sys.modules[f"iglu.{n}"] = m; sp.loader.exec_module(m)
from iglu.modbus import ModbusTcpClient, ModbusException
from iglu.writes import WRITABLE, to_raw, from_raw, CURVE_KEYS

mem = {329 + i: 320 for i in range(9)}
async def handle(r, w):
    try:
        while True:
            h = await r.readexactly(7); tid, _, ln, u = struct.unpack(">HHHB", h)
            b = await r.readexactly(ln - 1); fc, a, x = struct.unpack(">BHH", b[:5])
            if fc == 6:
                if a not in mem: resp = struct.pack(">BB", 0x86, 2)
                else: mem[a] = x; resp = b[:5]
            elif fc == 3: resp = struct.pack(f">BB{x}H", 3, 2 * x, *[mem.get(a + i, 0) for i in range(x)])
            else: resp = struct.pack(">BB", fc | 0x80, 1)
            w.write(struct.pack(">HHHB", tid, 0, len(resp) + 1, u) + resp); await w.drain()
    except asyncio.IncompleteReadError: w.close()

async def main():
    srv = await asyncio.start_server(handle, "127.0.0.1", 15030)
    c = ModbusTcpClient("127.0.0.1", 15030)
    spec = WRITABLE["iglu_heating_curve_m20"]; pdu = spec["addr"] - 1
    assert pdu == 329
    raw = to_raw(spec, 37.5); assert raw == 375
    assert await c.write_single(3, pdu, raw) == 375
    assert (await c.read_holding(3, pdu, 1)) == [375] and from_raw(spec, 375) == 37.5
    cs = WRITABLE["iglu_curve_offset"]; r = to_raw(cs, -2.5); assert r == 0x10000 - 25 and from_raw(cs, r) == -2.5
    for bad in (19.9, 50.1): 
        try: to_raw(spec, bad); raise SystemExit("range check failed")
        except ValueError: pass
    try: await c.write_single(3, 5, 1); raise SystemExit("exception not raised")
    except ModbusException as e: assert e.code == 2
    assert len(CURVE_KEYS) == 9 and [WRITABLE[k]["addr"] for k in CURVE_KEYS] == list(range(330, 339))
    await c.close(); srv.close(); print("WRITE TESTS OK")
asyncio.run(main())
