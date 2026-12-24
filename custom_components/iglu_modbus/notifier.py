"""Messages for alarms and warnings: a Home Assistant notification (other channels such as Discord may come later).

Rules (agreed with the user):
- One message per alarm/warning signal until somebody has pressed "Check" - a signal that comes back after a
  minute or an hour does not send again.
- Alarms: reminder every 12 hours while the alarm is still active and not checked. Warnings: only once.
- Nothing is sent when an alarm ends. "Check" removes the message in Home Assistant.
- Test alarms (simulate_alarm) are silent unless the call has notify: true.
Nothing is read from or written to the pump here.
"""

from __future__ import annotations

import logging
import time
from datetime import datetime
from typing import TYPE_CHECKING, Any
from zoneinfo import ZoneInfo

from homeassistant.core import HomeAssistant

from .const import CONF_LANGUAGE, DEFAULT_LANGUAGE, DOMAIN

if TYPE_CHECKING:
    from homeassistant.config_entries import ConfigEntry

_LOGGER = logging.getLogger(__name__)

CONF_NOTIFY_HA = "notify_ha"
CONF_NOTIFY_WARNINGS = "notify_warnings"
REMIND_SECONDS = 12 * 3600

_TEXT = {
    "en": {
        "Alarm": "IGLU alarm", "Warning": "IGLU warning", "test": "test",
        "since": "since", "again": "Still not checked since", "how": "Press Check on the Alarms page of the IGLU dashboard to acknowledge.",
        "mon": ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"],
    },
    "da": {
        "Alarm": "IGLU alarm", "Warning": "IGLU advarsel", "test": "test",
        "since": "siden", "again": "Stadig ikke kvitteret siden", "how": "Tryk Check på alarmsiden i IGLU-dashboardet for at kvittere.",
        "mon": ["jan", "feb", "mar", "apr", "maj", "jun", "jul", "aug", "sep", "okt", "nov", "dec"],
    },
}


class AlarmNotifier:
    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self._hass = hass
        self._entry = entry
        self.log: Any = None  # AlarmLog (set by the log)
        self.notified: dict[str, float] = {}  # key -> time of the last message; kept until the key is checked
        self._names: dict[str, dict[str, str]] = {}
        self.sim_notify: set[str] = set()  # test alarms that may send (simulate_alarm notify: true)

    # ---- settings -------------------------------------------------------------------------------
    @property
    def _opts(self) -> dict[str, Any]:
        return self._entry.options

    def _lang(self) -> str:
        code = self._opts.get(CONF_LANGUAGE, DEFAULT_LANGUAGE)
        if code not in _TEXT:
            code = str(self._hass.config.language or "en")[:2]
        return code if code in _TEXT else "en"

    async def _name(self, key: str, lang: str) -> str:
        from .frontend import _entity_texts  # late import: frontend imports this package

        if lang not in self._names:  # the file is read once, outside the event loop
            self._names[lang] = (await self._hass.async_add_executor_job(_entity_texts, lang))[0]
        return self._names[lang].get(key, key)

    def _when(self, ts: float, lang: str) -> str:
        try:
            tz = ZoneInfo(self._hass.config.time_zone)
        except Exception:  # noqa: BLE001
            tz = None
        d = datetime.fromtimestamp(ts, tz)
        return f"{d.day} {_TEXT[lang]['mon'][d.month - 1]}, {d:%H:%M}"

    @staticmethod
    def _nid(key: str) -> str:
        return f"{DOMAIN}_alarm_{key}"

    # ---- events from the alarm log ----------------------------------------------------------------
    async def async_started(self, ev: dict[str, Any]) -> None:
        """A new alarm/warning entry was logged."""
        key = ev["key"]
        if ev.get("sim") and key not in self.sim_notify:
            return
        if ev["type"] == "Warning" and not self._opts.get(CONF_NOTIFY_WARNINGS, True):
            return
        if key in self.notified:
            return  # already sent and not checked yet: no new message
        if await self._send(ev, reminder=False):
            self.notified[key] = time.time()
            self.log.save()

    async def async_remind(self, _now: Any = None) -> None:
        """Alarms only: again every 12 hours while still active and not checked."""
        if self.log is None:
            return
        for key, ev in list(self.log.open_events().items()):
            if ev["type"] != "Alarm" or ev.get("ack") is not None or key not in self.notified:
                continue
            if ev.get("sim") and key not in self.sim_notify:
                continue
            if time.time() - self.notified[key] >= REMIND_SECONDS and await self._send(ev, reminder=True):
                self.notified[key] = time.time()
                self.log.save()

    async def async_checked(self, keys: set[str]) -> None:
        """Checked (or test entries deleted): the signal may send again, and the messages disappear."""
        for key in keys:
            self.notified.pop(key, None)
            self.sim_notify.discard(key)
            nid = self._nid(key)
            try:
                await self._hass.services.async_call("persistent_notification", "dismiss", {"notification_id": nid})
            except Exception:  # noqa: BLE001
                pass
        if keys:
            self.log.save()

    # ---- sending ---------------------------------------------------------------------------------
    async def _send(self, ev: dict[str, Any], reminder: bool) -> bool:
        lang = self._lang()
        t = _TEXT[lang]
        key, kind = ev["key"], ev["type"]
        name = await self._name(key, lang)
        title = t[kind] + (f" ({t['test']})" if ev.get("sim") else "")
        since = self._when(ev["on"], lang)
        message = f"{name} - {t['again'] if reminder else t['since']} {since}.\n{t['how']}" if reminder else f"{name} {t['since']} {since}.\n{t['how']}"
        nid = self._nid(key)
        ok = False
        if self._opts.get(CONF_NOTIFY_HA, True):
            try:
                await self._hass.services.async_call(
                    "persistent_notification", "create", {"title": title, "message": message, "notification_id": nid}
                )
                ok = True
            except Exception:  # noqa: BLE001
                _LOGGER.warning("Could not create the Home Assistant notification", exc_info=True)
        return ok
