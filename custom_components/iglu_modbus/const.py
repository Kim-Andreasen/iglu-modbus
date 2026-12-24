"""Constants for the IGLU Modbus integration."""

from datetime import timedelta

DOMAIN = "iglu_modbus"

CONF_UNIT_ID = "unit_id"
CONF_FAST_INTERVAL = "fast_interval"
CONF_ADDRESS_OFFSET = "address_offset"
CONF_WORD_ORDER = "word_order"
CONF_BIT_OFFSET = "bit_address_offset"
CONF_CODE = "control_code"
CONF_AUTO_LOCK = "auto_lock_minutes"
CONF_LANGUAGE = "language"
LANGUAGES = ["auto", "en", "da"]  # auto = follow the Home Assistant user language
DEFAULT_LANGUAGE = "auto"
DEFAULT_AUTO_LOCK = 60

DEFAULT_PORT = 11502  # verified 2026-12-10 in the IGLU web UI
DEFAULT_UNIT_ID = 3  # verified 2026-12-10 in the IGLU web UI (TCP settings: port 11502, id 3)
DEFAULT_FAST_INTERVAL = 15
# Documented address -> FC3 PDU address. Verified 2026-12-10: Outdoor_T doc 23 is read at 22,
# Water_Out_T 24 -> 23, Heating curve 330 -> 329 etc.
DEFAULT_ADDRESS_OFFSET = -1
# Bit registers (alarms/status/setting bits) are NOT verified live yet. Same offset as words is the only
# consistent choice (bit 0 + word -1 would make doc 301 and 302 collide). Consequence: the alarm word at
# documented address 0 has no valid Modbus address -> those 6 alarm entities stay unavailable until checked.
DEFAULT_BIT_OFFSET = -1

WORD_ORDER_AUTO = "auto"
WORD_ORDER_HI_LO = "hi_lo"
WORD_ORDER_LO_HI = "lo_hi"
DEFAULT_WORD_ORDER = WORD_ORDER_AUTO

# poll groups -> interval (fast comes from the options)
GROUP_INTERVALS = {
    "fast": None,
    "counters": timedelta(seconds=60),
    "settings": timedelta(seconds=300),
}

# read blocks: merge registers when the gap is small, never read more than this many words at once
MAX_GAP = 8
MAX_BLOCK = 100

REQUEST_GAP = 0.05
REQUEST_TIMEOUT = 5.0

LEGACY_DOMAIN = "iglu_heatpump"  # the first draft of this integration; its entities are taken over
DEVICE_NAME = "IGLU Modbus"
DEVICE_MODEL = "IGLU Mono 8 (Carel)"
MANUFACTURER = "IGLU TECH"
