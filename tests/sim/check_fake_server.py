"""Test reader.py against a fake IGLU Modbus TCP server filled with the display snapshot values.

Usage: python test_fake_server.py <path to custom_components/iglu_modbus> <IGLU-Modbus-registers-8-English.xlsx>
Loads the package modules without running __init__.py (no Home Assistant needed).
"""

from __future__ import annotations

import asyncio
import importlib.util
import struct
import sys
import types

import openpyxl

PKG_DIR, XLSX = sys.argv[1], sys.argv[2]

pkg = types.ModuleType("iglu")
pkg.__path__ = [PKG_DIR]
sys.modules["iglu"] = pkg
for name in ("const", "modbus", "registers", "reader"):
    spec = importlib.util.spec_from_file_location(f"iglu.{name}", f"{PKG_DIR}/{name}.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[f"iglu.{name}"] = mod
    spec.loader.exec_module(mod)

from iglu.modbus import ModbusTcpClient  # noqa: E402
from iglu.reader import GroupReader, WordOrderState  # noqa: E402
from iglu.registers import REGISTERS  # noqa: E402

UNREADABLE_DOC0 = {r["key"] for r in REGISTERS if r["addr"] == 0}

OFFSET = -1
BY_SRC = {r["src"].replace("_", "").lower(): r for r in REGISTERS}


def snapshot() -> dict[str, object]:
    ws = openpyxl.load_workbook(XLSX, data_only=True)["IGLU Parameters"]
    out = {}
    for row in ws.iter_rows(min_row=2, values_only=True):
        param, val = row[1], row[2]
        r = BY_SRC.get(str(param).replace("_", "").lower())
        if r:
            out[r["key"]] = val
    return out


def encode(snap: dict[str, object], order: str) -> dict[int, int]:
    """documented address -> word"""
    mem: dict[int, int] = {}
    for r in REGISTERS:
        if r["key"] not in snap:
            continue
        v = snap[r["key"]]
        if r["kind"] == "binary":
            raw = 1 if v in (True, "TRUE") else 0
            mem[r["addr"]] = mem.get(r["addr"], 0) | (raw << r["bit"])
            continue
        if r["enum"]:
            rev = {}
            for k, t in r["enum"].items():
                rev[t] = k
            # snapshot holds the English text; map through the sheet's dropdown order
            eng = {"Water Out": 0, "Air-water mono": 2, "Auto": 0, "Compressor and heating elements": 0,
                   "Curve1": 0, "---": 0, "----": 0, "TRUE": 1, "FALSE": 0}
            raw = eng.get(str(v), 0)
            if r["bit"] is not None:
                mem[r["addr"]] = mem.get(r["addr"], 0) | (raw << r["bit"])
            else:
                mem[r["addr"]] = raw
            continue
        raw = round(float(v) / r["scale"])
        if r["words"] == 2:
            hi, lo = raw >> 16, raw & 0xFFFF
            a, b = (hi, lo) if order == "hi_lo" else (lo, hi)
            mem[r["addr"]], mem[r["addr"] + 1] = a, b
        else:
            mem[r["addr"]] = raw & 0xFFFF
    return mem


async def serve(mem: dict[int, int], holes: set[int], port: int) -> asyncio.base_events.Server:
    async def handle(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        try:
            while True:
                hdr = await reader.readexactly(7)
                tid, _p, ln, unit = struct.unpack(">HHHB", hdr)
                body = await reader.readexactly(ln - 1)
                fc, addr, count = struct.unpack(">BHH", body[:5])
                docs = [addr - OFFSET + i for i in range(count)]
                if fc != 3:
                    resp = struct.pack(">BB", fc | 0x80, 1)
                elif any(d in holes for d in docs):
                    resp = struct.pack(">BB", 0x83, 2)
                else:
                    words = [mem.get(d, 0) for d in docs]
                    resp = struct.pack(f">BB{count}H", 3, count * 2, *words)
                writer.write(struct.pack(">HHHB", tid, 0, len(resp) + 1, unit) + resp)
                await writer.drain()
        except asyncio.IncompleteReadError:
            writer.close()

    return await asyncio.start_server(handle, "127.0.0.1", port)


HOLES_NOW: set[int] = set()


async def run(order_on_wire: str, holes: set[int], port: int) -> None:
    HOLES_NOW.clear()
    HOLES_NOW.update(holes)
    snap = snapshot()
    srv = await serve(encode(snap, order_on_wire), holes, port)
    client = ModbusTcpClient("127.0.0.1", port)
    wo = WordOrderState("auto")
    data = {}
    for group in ("fast", "counters", "settings"):
        regs = [r for r in REGISTERS if r["group"] == group]
        rd = GroupReader(client, 1, OFFSET, wo, regs)
        data.update(await rd.read())
        print(f"  {group}: {len(rd.blocks)} blocks, split={sum(b.split for b in rd.blocks)}, "
              f"failed={sorted(rd.failed_keys)[:5]}")
    await client.close()
    srv.close()
    bad = []
    for k, v in snap.items():
        got = data.get(k)
        r = next(r for r in REGISTERS if r["key"] == k)
        if r["kind"] == "binary":
            exp = v in (True, "TRUE")
        elif r["enum"]:
            continue
        else:
            exp = float(v)
        if k in UNREADABLE_DOC0:
            continue  # documented address 0 is read at PDU 0 (the simulator cannot serve it); only must not raise
        if r["addr"] in HOLES_NOW:
            assert got is None, (k, got)
            continue
        if got != exp and not (isinstance(got, float) and abs(got - exp) < 1e-6):
            bad.append((k, exp, got))
    print(f"  wire={order_on_wire} detected={wo.detected} checked={len(snap)} mismatches={bad}")
    for k in ("iglu_outdoor_t", "iglu_water_out_t", "iglu_cop", "iglu_energy_heating", "iglu_time_compressor1",
              "iglu_system_type", "iglu_controll_mode", "iglu_heating_curve_m20", "iglu_compressor_on"):
        print(f"    {k} = {data.get(k)!r}")
    assert not bad and wo.detected == order_on_wire


async def main() -> None:
    print("hi_lo, no holes")
    await run("hi_lo", set(), 15021)
    print("lo_hi, holes at 16,17,29,300-301 -> fallback")
    await run("lo_hi", {16, 17, 29, 301}, 15022)
    print("ALL OK")


asyncio.run(main())
