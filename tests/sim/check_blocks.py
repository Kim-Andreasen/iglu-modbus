"""Startup/poll cost: with the document's address 0 and offset -1 only that one register is read alone."""
import importlib, sys
from pathlib import Path
sys.path.insert(0, str(Path(sys.argv[1]).parent))
reg = importlib.import_module("iglu_modbus.registers"); rd = importlib.import_module("iglu_modbus.reader")
S = type("S", (), {"active": "lo_hi"})()
def requests(group, off):
    regs = [r for r in reg.REGISTERS if r["group"] == group]
    gr = rd.GroupReader(None, 3, off, S, regs, off)
    n = 0
    for b in gr.blocks:
        if b.split or b.start + off < 0:
            n += len({r["addr"] for r in regs if rd.reg_kind(r, gr.separate_bits) == b.kind and b.start <= r["addr"] < b.start + b.count})
        else:
            n += 1
    return n, gr
n, gr = requests("fast", -1)
assert n <= 8, n  # was 53
assert any(b.start == 0 and b.count == 1 and b.split for b in gr.blocks)
assert all(b.start - 1 >= 0 or b.split for b in gr.blocks)
n0, gr0 = requests("fast", 0)  # offset 0: nothing is cut
assert not any(b.split for b in gr0.blocks)
print("blocks ok", n)
