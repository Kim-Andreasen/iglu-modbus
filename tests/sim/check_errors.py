"""Check the readable error messages of modbus.py: refused port, silent server, closing server."""
import asyncio, importlib.util, sys, types
pkg = sys.argv[1]
sys.modules['iglu_pkg'] = types.ModuleType('iglu_pkg'); sys.modules['iglu_pkg'].__path__ = [pkg]
def load(n):
    sp = importlib.util.spec_from_file_location(f'iglu_pkg.{n}', f'{pkg}/{n}.py'); m = importlib.util.module_from_spec(sp)
    sys.modules[f'iglu_pkg.{n}'] = m; sp.loader.exec_module(m); return m
load('const'); mb = load('modbus'); mb.REQUEST_TIMEOUT = 0.5

async def main():
    c = mb.ModbusTcpClient('127.0.0.1', 1)
    try: await c.read_holding(3, 0, 1)
    except mb.ModbusError as e: print('refused :', e); assert 'connect failed' in str(e)
    async def silent(r, w): await asyncio.sleep(5)
    srv = await asyncio.start_server(silent, '127.0.0.1', 0); port = srv.sockets[0].getsockname()[1]
    c = mb.ModbusTcpClient('127.0.0.1', port)
    try: await c.read_holding(3, 0, 1)
    except mb.ModbusError as e: print('silent  :', e); assert 'no reply' in str(e)
    srv.close()
    async def closer(r, w): w.close()
    srv = await asyncio.start_server(closer, '127.0.0.1', 0); port = srv.sockets[0].getsockname()[1]
    c = mb.ModbusTcpClient('127.0.0.1', port)
    try: await c.read_holding(3, 0, 1)
    except mb.ModbusError as e: print('closing :', e)
    srv.close(); print('ERROR TESTS OK')
asyncio.run(main())
