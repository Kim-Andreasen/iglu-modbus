import pathlib
ROOT = pathlib.Path(__file__).resolve().parents[1]
PKG = ROOT / "custom_components" / "iglu_modbus"
SCRIPTS = ROOT / "tests" / "sim"
