"""Run the standalone offline checks (simulated device, no Home Assistant needed)."""
import os, subprocess, sys, pytest
from conftest import PKG, SCRIPTS, ROOT

XLSX = ROOT / "IGLU-Modbus-registers-8-English.xlsx"  # manufacturer document, not in the repo

@pytest.mark.parametrize("name", ["test_write", "test_bits", "test_lock", "test_errors", "test_migrate", "test_alarms", "test_notify", "test_blocks"])
def test_script(name):
    env = dict(os.environ, PYTHONPATH=str(PKG.parent))
    r = subprocess.run([sys.executable, str(SCRIPTS / f"{name.replace('test_','check_')}.py"), str(PKG)], capture_output=True, text=True, env=env, timeout=300)
    assert r.returncode == 0, r.stdout[-800:] + r.stderr[-800:]

@pytest.mark.skipif(not XLSX.exists(), reason="manufacturer register document not present")
def test_fake_server():
    r = subprocess.run([sys.executable, str(SCRIPTS / "check_fake_server.py"), str(PKG), str(XLSX)], capture_output=True, text=True, timeout=300)
    assert r.returncode == 0, r.stdout[-800:] + r.stderr[-800:]
