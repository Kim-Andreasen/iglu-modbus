"""Minimal async Modbus TCP client (FC3 read, FC6 write single register).

No external dependencies: one TCP connection, requests serialized by a lock,
automatic reconnect on error. (Same design as huawei_emma.)
"""

from __future__ import annotations

import asyncio
import logging
import struct

from .const import REQUEST_GAP, REQUEST_TIMEOUT

_LOGGER = logging.getLogger(__name__)

EXCEPTIONS = {
    1: "Illegal function",
    2: "Illegal data address",
    3: "Illegal data value",
    4: "Slave device failure",
    5: "Acknowledge",
    6: "Slave device busy",
    10: "Gateway path unavailable",
    11: "Gateway target device failed to respond",
}


class ModbusError(Exception):
    """Communication error."""


class _Phase(Exception):
    """Internal: wraps a low-level error with the phase it happened in (for readable messages)."""

    def __init__(self, phase: str, err: BaseException) -> None:
        super().__init__(f"{phase}: {err!r}")
        self.phase = phase
        self.err = err


def _describe(err: BaseException) -> str:
    """Short, human readable reason for log messages."""
    if isinstance(err, _Phase):
        return f"{err.phase} ({err.err!r})"
    if isinstance(err, asyncio.IncompleteReadError):
        return "device closed the connection (no complete reply)"
    return repr(err)


class ModbusException(ModbusError):
    """Device answered with a Modbus exception."""

    def __init__(self, code: int) -> None:
        super().__init__(f"Modbus exception {code}: {EXCEPTIONS.get(code, 'unknown')}")
        self.code = code


class ModbusTcpClient:
    """Tiny Modbus TCP client."""

    def __init__(self, host: str, port: int) -> None:
        self.host = host
        self.port = port
        self._reader: asyncio.StreamReader | None = None
        self._writer: asyncio.StreamWriter | None = None
        self._lock = asyncio.Lock()
        self._tid = 0

    @property
    def connected(self) -> bool:
        return self._writer is not None and not self._writer.is_closing()

    async def _connect(self) -> None:
        _LOGGER.debug("Connecting to %s:%s", self.host, self.port)
        try:
            self._reader, self._writer = await asyncio.wait_for(
                asyncio.open_connection(self.host, self.port), timeout=REQUEST_TIMEOUT
            )
        except asyncio.TimeoutError as err:
            raise _Phase("TCP connect timed out - no answer from the module (network/module down?)", err) from err
        except OSError as err:
            raise _Phase(f"TCP connect failed errno {err.errno} (unreachable or refused - another client holding the port?)", err) from err

    async def close(self) -> None:
        async with self._lock:
            await self._close()

    async def _close(self) -> None:
        if self._writer is not None:
            self._writer.close()
            try:
                await self._writer.wait_closed()
            except Exception:  # noqa: BLE001
                pass
        self._reader = self._writer = None

    async def read_holding(self, unit: int, address: int, count: int) -> list[int]:
        """Read `count` holding registers (FC3) at PDU address. Retries once on connection problems."""
        if address < 0:
            raise ModbusException(2)
        async with self._lock:
            for attempt in (1, 2):
                try:
                    if not self.connected:
                        await self._connect()
                    regs = await self._request(unit, address, count)
                    await asyncio.sleep(REQUEST_GAP)
                    return regs
                except ModbusException:
                    await asyncio.sleep(REQUEST_GAP)
                    raise
                except (OSError, asyncio.TimeoutError, asyncio.IncompleteReadError, ModbusError, _Phase) as err:
                    await self._close()
                    if attempt == 2:
                        raise ModbusError(f"{self.host}:{self.port} unit {unit} @{address}: {_describe(err)}") from err
                    await asyncio.sleep(0.5)
        raise ModbusError("unreachable")

    async def write_single(self, unit: int, address: int, value: int) -> int:
        """Write one holding register (FC6) at PDU address; returns the echoed value."""
        if address < 0 or not 0 <= value <= 0xFFFF:
            raise ModbusException(2)
        async with self._lock:
            for attempt in (1, 2):
                try:
                    if not self.connected:
                        await self._connect()
                    echoed = await self._request_write(unit, address, value)
                    await asyncio.sleep(REQUEST_GAP)
                    return echoed
                except ModbusException:
                    await asyncio.sleep(REQUEST_GAP)
                    raise
                except (OSError, asyncio.TimeoutError, asyncio.IncompleteReadError, ModbusError, _Phase) as err:
                    await self._close()
                    if attempt == 2:
                        raise ModbusError(f"{self.host}:{self.port} unit {unit} write @{address}: {_describe(err)}") from err
                    await asyncio.sleep(0.5)
        raise ModbusError("unreachable")

    async def _recv(self, n: int) -> bytes:
        assert self._reader
        try:
            return await asyncio.wait_for(self._reader.readexactly(n), timeout=REQUEST_TIMEOUT)
        except asyncio.TimeoutError as err:
            raise _Phase("connected, but the module sent no reply (Modbus server hung / busy / other client?)", err) from err

    async def _exchange(self, unit: int, pdu: bytes) -> bytes:
        assert self._reader and self._writer
        self._tid = (self._tid + 1) & 0xFFFF
        self._writer.write(struct.pack(">HHHB", self._tid, 0, len(pdu) + 1, unit) + pdu)
        await self._writer.drain()
        while True:
            header = await self._recv(7)
            tid, _proto, length, _unit = struct.unpack(">HHHB", header)
            body = await self._recv(length - 1)
            if tid == self._tid:
                return body
            _LOGGER.debug("Discarding stale response tid=%s (want %s)", tid, self._tid)

    async def _request_write(self, unit: int, address: int, value: int) -> int:
        body = await self._exchange(unit, struct.pack(">BHH", 6, address, value))
        if body[0] & 0x80:
            raise ModbusException(body[1])
        if body[0] != 6 or len(body) < 5:
            raise ModbusError(f"Unexpected write response {body.hex()}")
        return struct.unpack(">H", body[3:5])[0]

    async def _request(self, unit: int, address: int, count: int) -> list[int]:
        assert self._reader and self._writer
        self._tid = (self._tid + 1) & 0xFFFF
        pdu = struct.pack(">BHH", 3, address, count)
        self._writer.write(struct.pack(">HHHB", self._tid, 0, len(pdu) + 1, unit) + pdu)
        await self._writer.drain()
        while True:
            header = await self._recv(7)
            tid, _proto, length, _unit = struct.unpack(">HHHB", header)
            body = await self._recv(length - 1)
            if tid == self._tid:
                break
            _LOGGER.debug("Discarding stale response tid=%s (want %s)", tid, self._tid)
        fc = body[0]
        if fc & 0x80:
            raise ModbusException(body[1])
        if fc != 3:
            raise ModbusError(f"Unexpected function code {fc}")
        data = body[2 : 2 + body[1]]
        if len(data) != count * 2:
            raise ModbusError(f"Short response: {len(data)} bytes, expected {count * 2}")
        return list(struct.unpack(f">{count}H", data))
