"""Block reading + decoding of IGLU registers (no Home Assistant imports, so it can be tested alone)."""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any

from .const import MAX_BLOCK, MAX_GAP, WORD_ORDER_AUTO, WORD_ORDER_HI_LO, WORD_ORDER_LO_HI
from .modbus import ModbusException, ModbusTcpClient

_LOGGER = logging.getLogger(__name__)


@dataclass
class WordOrderState:
    """Shared between groups. 'auto' is resolved once from the 32-bit counters and then locked."""

    setting: str = WORD_ORDER_AUTO
    detected: str | None = None

    @property
    def active(self) -> str:
        if self.setting != WORD_ORDER_AUTO:
            return self.setting
        return self.detected or WORD_ORDER_HI_LO


@dataclass
class Block:
    kind: str  # "bit" (registers read as bit fields) or "word"
    start: int  # documented address
    count: int
    split: bool = False  # device refused the whole block -> read register by register
    bad: set[int] = field(default_factory=set)  # documented addresses the device refuses


def reg_kind(reg: dict[str, Any], separate_bits: bool = True) -> str:
    return "bit" if separate_bits and reg["bit"] is not None else "word"


def build_blocks(regs: list[dict[str, Any]], separate_bits: bool = True) -> list[Block]:
    """Group the word addresses used by `regs` into contiguous-ish read blocks. Bit and word registers are
    kept apart only when they use different address offsets."""
    if not separate_bits:
        return _build("word", regs)
    blocks: list[Block] = []
    for kind in ("bit", "word"):
        blocks += _build(kind, [r for r in regs if reg_kind(r) == kind])
    return blocks


def _build(kind: str, regs: list[dict[str, Any]]) -> list[Block]:
    addrs = sorted({r["addr"] + i for r in regs for i in range(r["words"])})
    blocks: list[Block] = []
    for a in addrs:
        if blocks:
            b = blocks[-1]
            end = b.start + b.count
            if a < end:
                continue
            if a - end <= MAX_GAP and a - b.start + 1 <= MAX_BLOCK:
                b.count = a - b.start + 1
                continue
        blocks.append(Block(kind, a, 1))
    return blocks


def _u32(words: list[int], order: str) -> int:
    hi, lo = (words[0], words[1]) if order == WORD_ORDER_HI_LO else (words[1], words[0])
    return (hi << 16) | lo


def decode(reg: dict[str, Any], words: list[int], order: str) -> Any:
    """Decode raw words for one register definition -> bool / int (enum) / float."""
    if reg["words"] == 2:
        value = _u32(words, order)
    else:
        value = words[0]
    if reg["bit"] is not None:
        value = (value >> reg["bit"]) & ((1 << reg["width"]) - 1)
        if reg["kind"] == "binary":
            return bool(value)
        return value
    if reg["signed"] and reg["words"] == 1 and value >= 0x8000:
        value -= 0x10000
    if reg["enum"]:
        return value
    scale = reg["scale"]
    if scale != 1:
        return round(value * scale, reg["precision"] if reg["precision"] is not None else 4)
    return value


_WARNED: set[tuple[int, str, int]] = set()


class GroupReader:
    """Reads all blocks for one poll group."""

    def __init__(
        self,
        client: ModbusTcpClient,
        unit: int,
        offset: int,
        word_order: WordOrderState,
        regs: list[dict[str, Any]],
        bit_offset: int | None = None,
    ) -> None:
        self.client = client
        self.unit = unit
        self.offsets = {"word": offset, "bit": offset if bit_offset is None else bit_offset}
        self.word_order = word_order
        self.regs = regs
        self.separate_bits = self.offsets["bit"] != self.offsets["word"]
        self.blocks = self._avoid_negative_pdu(build_blocks(regs, self.separate_bits))
        self.failed_keys: set[str] = set()

    def _avoid_negative_pdu(self, blocks: list[Block]) -> list[Block]:
        """A block that would start at PDU -1 (documented address 0 with offset -1) is cut in two: the first
        register alone (read at PDU 0, see _read_block) and the rest as a normal block. Reading the whole block
        register by register cost ~50 requests on every poll."""
        out: list[Block] = []
        for b in blocks:
            if b.start + self.offsets[b.kind] < 0 and b.count > 1:
                first = Block(b.kind, b.start, 1)
                first.split = True
                out += [first, Block(b.kind, b.start + 1, b.count - 1)]
            else:
                out.append(b)
        return out

    async def _read_block(self, b: Block, words: dict[tuple[str, int], int]) -> None:
        off = self.offsets[b.kind]
        if not b.split and b.start + off < 0:
            b.split = True  # documented address 0 cannot be part of a block (see below)
        if not b.split:
            try:
                values = await self.client.read_holding(self.unit, b.start + off, b.count)
            except ModbusException as err:
                if err.code not in (2, 3):
                    raise
                _LOGGER.info(
                    "Block @%s x%s refused (%s) - reading register by register from now on", b.start, b.count, err
                )
                b.split = True
            else:
                for i, v in enumerate(values):
                    words[(b.kind, b.start + i)] = v
                return
        used = sorted(
            {r["addr"] for r in self.regs if reg_kind(r, self.separate_bits) == b.kind and b.start <= r["addr"] < b.start + b.count}
        )
        for addr in used:
            if addr in b.bad:
                continue
            n = max(r["words"] for r in self.regs if r["addr"] == addr and reg_kind(r, self.separate_bits) == b.kind)
            pdu = addr + off
            if pdu < 0 and addr == 0:
                # The manufacturer's document lists the first alarm word at address 0. Counting from 1 would put it at
                # PDU -1, which does not exist; PDU 0 does answer, so the document's 0 is read as PDU 0.
                pdu = 0
            elif pdu < 0:
                _LOGGER.log(
                    logging.DEBUG if (addr, b.kind, off) in _WARNED else logging.WARNING,
                    "Register %s (%s) has no valid Modbus address with offset %s - skipped",
                    addr, b.kind, off,
                )
                _WARNED.add((addr, b.kind, off))
                b.bad.add(addr)
                continue
            try:
                values = await self.client.read_holding(self.unit, pdu, n)
            except ModbusException as err:
                if err.code not in (2, 3):
                    raise
                _LOGGER.warning("Register %s (PDU %s) not supported: %s", addr, pdu, err)
                b.bad.add(addr)
                continue
            for i, v in enumerate(values):
                words[(b.kind, addr + i)] = v

    async def read(self) -> dict[str, Any]:
        """Read and decode. Raises ModbusError if the connection fails."""
        words: dict[tuple[str, int], int] = {}
        for b in self.blocks:
            await self._read_block(b, words)
        self._detect_word_order(words)
        order = self.word_order.active
        data: dict[str, Any] = {}
        failed: set[str] = set()
        for r in self.regs:
            raw = [words.get((reg_kind(r, self.separate_bits), r["addr"] + i)) for i in range(r["words"])]
            if any(w is None for w in raw):
                data[r["key"]] = None
                failed.add(r["key"])
                continue
            try:
                data[r["key"]] = decode(r, raw, order)  # type: ignore[arg-type]
            except Exception as err:  # noqa: BLE001
                _LOGGER.debug("Decode failed for %s: %s", r["key"], err)
                data[r["key"]] = None
        self.failed_keys = failed
        return data

    def _detect_word_order(self, words: dict[tuple[str, int], int]) -> None:
        """Counters only grow and are far below 2^16 * 2^16; the wrong order makes them huge.

        Pick the order giving the smaller total and lock it. Undecided while every high/low pair is
        symmetric (e.g. all counters zero).
        """
        st = self.word_order
        if st.setting != WORD_ORDER_AUTO or st.detected:
            return
        pairs = [
            (words[("word", r["addr"])], words[("word", r["addr"] + 1)])
            for r in self.regs
            if r["words"] == 2 and ("word", r["addr"]) in words and ("word", r["addr"] + 1) in words
        ]
        if not pairs:
            return
        hi_lo = sum((a << 16) | b for a, b in pairs)
        lo_hi = sum((b << 16) | a for a, b in pairs)
        if hi_lo == lo_hi:
            return
        st.detected = WORD_ORDER_HI_LO if hi_lo < lo_hi else WORD_ORDER_LO_HI
        _LOGGER.info("32-bit word order detected: %s (pairs: %s)", st.detected, pairs[:4])
