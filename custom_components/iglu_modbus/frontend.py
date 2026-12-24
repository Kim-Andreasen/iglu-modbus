"""Serve the IGLU dashboard card and tell it which entity belongs to which register key."""

from __future__ import annotations

import json
import logging
import zlib
from pathlib import Path
from typing import Any

import voluptuous as vol

from homeassistant.components import websocket_api
from homeassistant.components.frontend import add_extra_js_url
from homeassistant.components.http import StaticPathConfig
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import entity_registry as er

from .const import CONF_FAST_INTERVAL, CONF_LANGUAGE, DEFAULT_FAST_INTERVAL, DEFAULT_LANGUAGE, DOMAIN

_LOGGER = logging.getLogger(__name__)

URL_BASE = f"/{DOMAIN}_static"
CARD_FILES = ("iglu-modbus-effects.js", "iglu-modbus-card.js", "iglu-modbus-sidebar.js")
FRONTEND_DIR = Path(__file__).parent / "frontend"
_FLAG = f"{DOMAIN}_frontend_registered"


def _version() -> str:
    """Newest modification time of the frontend files: the browser fetches a file again when it changed."""
    newest = 0
    for path in FRONTEND_DIR.rglob("*"):
        if path.is_file():
            newest = max(newest, int(path.stat().st_mtime))
    return str(newest)


async def async_register_frontend(hass: HomeAssistant) -> None:
    """Register the static path, the card script and the websocket command once per HA run."""
    if hass.data.get(_FLAG):
        return
    version = await hass.async_add_executor_job(_version)
    # Stamp = CRC32 of each file: a changed file is always fetched again (no stale cache, also over network shares).
    def _stamp(name: str) -> str:
        try:
            return f"{version}-{zlib.crc32((FRONTEND_DIR / name).read_bytes()):08x}"
        except OSError:
            return version

    # cache_headers=False: the browser asks again on every load, so a changed card shows after F5.
    await hass.http.async_register_static_paths([StaticPathConfig(URL_BASE, str(FRONTEND_DIR), False)])
    for name in CARD_FILES:
        add_extra_js_url(hass, f"{URL_BASE}/{name}?v={await hass.async_add_executor_job(_stamp, name)}")
    websocket_api.async_register_command(hass, websocket_get_config)
    websocket_api.async_register_command(hass, websocket_alarm_log)
    hass.data[_FLAG] = True
    hass.data[_FLAG + "_version"] = version
    _LOGGER.debug("IGLU card registered (frontend version %s)", version)


def resolve_all(hass: HomeAssistant, entry) -> dict[str, str]:
    """entity_id of every enabled entity of this entry, by register key (any platform)."""
    registry = er.async_get(hass)
    prefix = f"{entry.entry_id}_"
    return {
        reg_entry.unique_id[len(prefix):]: reg_entry.entity_id
        for reg_entry in er.async_entries_for_config_entry(registry, entry.entry_id)
        if reg_entry.unique_id and reg_entry.unique_id.startswith(prefix) and not reg_entry.disabled
    }


def _entity_texts(language: str) -> tuple[dict[str, str], dict[str, dict[str, str]]]:
    """Entity names and state texts by register key in the given language (falls back to English)."""
    folder = Path(__file__).parent / "translations"
    path = folder / f"{language}.json"
    if not path.is_file():
        path = folder / "en.json"
    try:
        entities = json.loads(path.read_text(encoding="utf-8")).get("entity", {})
    except (OSError, ValueError):
        return {}, {}
    names: dict[str, str] = {}
    states: dict[str, dict[str, str]] = {}
    for platform in entities.values():
        for key, item in platform.items():
            if "name" in item:
                names[key] = item["name"]
            if item.get("state"):
                states[key] = item["state"]
    return names, states


@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/config", vol.Optional("language"): str})
@websocket_api.async_response
async def websocket_get_config(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    entries = [e for e in hass.config_entries.async_entries(DOMAIN) if e.state is ConfigEntryState.LOADED]
    if not entries:
        connection.send_error(msg["id"], "not_configured", "IGLU Modbus is not set up")
        return
    entry = entries[0]
    conf = {**entry.data, **entry.options}
    chosen = conf.get(CONF_LANGUAGE, DEFAULT_LANGUAGE)
    forced = chosen in ("en", "da")  # set in the integration options; "auto" follows the Home Assistant user language
    language = chosen if forced else str(msg.get("language") or "en")[:2].lower()
    names, states = await hass.async_add_executor_job(_entity_texts, language)
    connection.send_result(
        msg["id"],
        {
            "title": entry.title,
            "keys": resolve_all(hass, entry),
            "names": names,
            "states": states,
            "language": language,
            "forced": forced,
            "version": hass.data.get(_FLAG + "_version", "0"),
            "fast_interval": int(conf.get(CONF_FAST_INTERVAL, DEFAULT_FAST_INTERVAL)),
        },
    )


@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/alarm_log"})
@callback
def websocket_alarm_log(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    """Alarm history, newest first (time stamps in epoch seconds)."""
    for entry in hass.config_entries.async_entries(DOMAIN):
        data = getattr(entry, "runtime_data", None)
        if entry.state is ConfigEntryState.LOADED and data is not None and data.alarms is not None:
            connection.send_result(msg["id"], {"events": data.alarms.events()})
            return
    connection.send_result(msg["id"], {"events": []})
