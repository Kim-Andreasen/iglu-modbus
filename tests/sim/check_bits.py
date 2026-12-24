"""Offline test of bit read-modify-write, enum and number writes (imports the real package, needs homeassistant)."""
import asyncio, struct, sys, types
sys.path.insert(0, sys.argv[1])  # custom_components dir
from iglu_modbus.modbus import ModbusTcpClient
from iglu_modbus.services import _write_bit, _write_enum, _write_field, _write_one

mem = {299: 0b0000_0010_0010_0001, 301: 0, 303: 2}  # ON, HotWaterEn(5), bit9 silent set; other words exist
mem[299] = (1 << 0) | (1 << 5) | (1 << 9)
async def handle(r, w):
    try:
        while True:
            h = await r.readexactly(7); tid, _, ln, u = struct.unpack(">HHHB", h)
            b = await r.readexactly(ln - 1); fc, a, x = struct.unpack(">BHH", b[:5])
            if fc == 6: mem[a] = x; resp = b[:5]
            else: resp = struct.pack(f">BB{x}H", 3, 2 * x, *[mem.get(a + i, 0) for i in range(x)])
            w.write(struct.pack(">HHHB", tid, 0, len(resp) + 1, u) + resp); await w.drain()
    except asyncio.IncompleteReadError: w.close()

async def main():
    srv = await asyncio.start_server(handle, "127.0.0.1", 15031)
    c = ModbusTcpClient("127.0.0.1", 15031)
    d = types.SimpleNamespace(client=c, unit=3, offset=-1, bit_offset=-1, write_lock=asyncio.Lock())
    before = mem[299]
    r = await _write_bit(d, "iglu_eco", True)               # set bit 2 only
    assert mem[299] == before | 4, bin(mem[299])
    r = await _write_bit(d, "iglu_on", False)                # clear bit 0 only
    assert mem[299] == (before | 4) & ~1, bin(mem[299])
    mem[299] ^= 1 << 3                                       # "app" changes another bit between our ops
    keep = mem[299]
    await _write_bit(d, "iglu_hot_water_en", True)           # already set -> no write, nothing changes
    assert mem[299] == keep
    await _write_enum(d, "iglu_disinfection_day", 5); assert mem[302] == 5
    await _write_one(d, "iglu_disinfection_hour", 23); assert mem[303] == 23
    try: await _write_one(d, "iglu_disinfection_hour", 24); raise SystemExit("range")
    except ValueError: pass
    r = await _write_one(d, "iglu_hot_water_hist", 2.5); assert mem[529] == 25 and r["value"] == 2.5
    mem[316] = 0b1010_0000_0000_0000                           # unknown upper bits set, field = 0
    r = await _write_field(d, "iglu_heat_type_mode", 1); assert mem[316] == 0b1010_0000_0000_0001, bin(mem[316])
    await _write_field(d, "iglu_heat_type_mode", 2); assert mem[316] == 0b1010_0000_0000_0010, bin(mem[316])
    mem[316] |= 1 << 8                                         # another bit changed by the pump/app
    await _write_field(d, "iglu_heat_type_mode", 0); assert mem[316] == 0b1010_0001_0000_0000, bin(mem[316])
    for bad in (16, -1):
        try: await _write_field(d, "iglu_heat_type_mode", bad); raise SystemExit("range")
        except ValueError: pass
    await c.close(); srv.close(); print("BIT/ENUM/NUMBER TESTS OK")
asyncio.run(main())
