"""Offline test of the control lock (code check, brute-force block, auto-lock)."""
import asyncio, sys, types
sys.path.insert(0, sys.argv[1])
from iglu_modbus import lock as L
from homeassistant.exceptions import ServiceValidationError

called = []
L.async_call_later = lambda hass, secs, cb: (called.append(secs), (lambda: called.append("cancel")))[1]

def make(opts):
    entry = types.SimpleNamespace(entry_id="e", options=opts, runtime_data=types.SimpleNamespace(allow_write=False))
    ent = L.IgluControlLock(entry, "1.2.3.4"); ent.hass = object(); ent.async_write_ha_state = lambda: None
    return entry, ent

async def main():
    entry, e = make({"control_code": "1234", "auto_lock_minutes": 30})
    assert e.is_locked and e.code_format == r"^\d+$"
    for bad in (None, "", "0000"):
        try: await e.async_unlock(code=bad); raise SystemExit("unlocked with bad code")
        except ServiceValidationError: pass
    assert e.is_locked and not entry.runtime_data.allow_write
    await e.async_unlock(code="1234"); assert not e.is_locked and entry.runtime_data.allow_write and called[-1] == 1800
    await e.async_lock(); assert e.is_locked and called[-1] == "cancel"
    for _ in range(5):                                    # brute force: 5 wrong -> blocked even with the right code
        try: await e.async_unlock(code="9")
        except ServiceValidationError: pass
    try: await e.async_unlock(code="1234"); raise SystemExit("block failed")
    except ServiceValidationError as err: assert "Wait" in str(err)
    assert e.is_locked
    entry2, e2 = make({})                                 # no code configured -> plain unlock
    assert e2.code_format is None
    await e2.async_unlock(); assert not e2.is_locked
    await e2._auto_lock(None); assert e2.is_locked
    print("LOCK TESTS OK")
asyncio.run(main())
