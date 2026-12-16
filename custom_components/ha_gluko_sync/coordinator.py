"""Koordinator: holt Nightscout-Daten und berechnet alle Sensorwerte."""
from __future__ import annotations

import logging
import os
import time
from datetime import datetime, timedelta
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.event import async_track_state_change_event
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .api import NightscoutAuthError, NightscoutConnectionError, nightscout_get
from .const import (
    CONF_AUTH,
    CONF_HIGH,
    CONF_LOG_ENABLED,
    CONF_LOG_PATH,
    CONF_LOW,
    CONF_NOTIFY_ENTITY,
    DEFAULT_LOG_PATH,
    LOG_PACKAGE,
    LOG_SKIP_TITLES,
    TREND_DE,
    ZONE_DE,
    CONF_URL,
    CONF_VERY_HIGH,
    CONF_VERY_LOW,
    DEFAULT_HIGH,
    DEFAULT_LOW,
    DEFAULT_VERY_HIGH,
    DEFAULT_VERY_LOW,
    DOMAIN,
    DUPLICATE_WINDOW_SECONDS,
    GRACE_HOURS,
    SCAN_INTERVAL_SECONDS,
    SENSOR_DAYS,
    STATS_INTERVAL_SECONDS,
    STORE_VERSION,
    WARMUP_DONE_KEYWORDS,
    WARMUP_KEYWORDS,
    WARMUP_MINUTES,
)

_LOGGER = logging.getLogger(__name__)

DAY_MS = 86_400_000


def _num(value: Any, digits: int | None = None) -> float | None:
    """Wandelt einen Wert in float um, sonst None."""
    try:
        result = float(value)
    except (TypeError, ValueError):
        return None
    return round(result, digits) if digits is not None else result


def _clean(value: Any) -> str | None:
    """Text bereinigen: Zeilenumbrueche und Semikolons entfernen, leere Werte als None."""
    if value is None:
        return None
    text = str(value).replace("\r", " ").replace("\n", " ").replace(";", ",").strip()
    return None if text in ("", "None", "null") else text


def _zone(value: float, very_low: float, low: float, high: float, very_high: float) -> str:
    if value < very_low:
        return "very_low"
    if value < low:
        return "low"
    if value <= high:
        return "in_range"
    if value <= very_high:
        return "high"
    return "very_high"


class GlukoSyncCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Fragt Nightscout ab und berechnet die Sensorwerte."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=DOMAIN,
            update_interval=timedelta(seconds=SCAN_INTERVAL_SECONDS),
        )
        self._entry = entry
        self._session = async_get_clientsession(hass)
        self._base = entry.data[CONF_URL].rstrip("/")
        self._auth = entry.data.get(CONF_AUTH, "")
        self._store = Store(hass, STORE_VERSION, f"{DOMAIN}.{entry.entry_id}")
        self._notify_start: float | None = None
        self._unsub_notify = None
        self._stats: list[tuple[int, float]] = []
        self._stats_ts = 0.0
        self._stats_loading = False
        self._log_sensor_start: float | None = None
        self._log_enabled = bool(entry.data.get(CONF_LOG_ENABLED, False))
        self._log_path = self._resolve_log_path(entry.data.get(CONF_LOG_PATH) or DEFAULT_LOG_PATH)

    def _resolve_log_path(self, path: str) -> str:
        """Relative Pfade beziehen sich auf den HA-Konfigurationsordner."""
        if os.path.isabs(path):
            return path
        return self.hass.config.path(path)

    def _append_log(self, line: str) -> None:
        """Haengt eine Zeile an die CSV-Datei an (laeuft im Executor)."""
        try:
            os.makedirs(os.path.dirname(self._log_path), exist_ok=True)
            with open(self._log_path, "a", encoding="utf-8") as fh:
                fh.write(line + "\n")
        except OSError as err:
            _LOGGER.warning("Dexcom-Log konnte nicht geschrieben werden (%s): %s", self._log_path, err)

    # ----- Persistenz & Benachrichtigungs-Listener -----

    async def async_load_store(self) -> None:
        stored = await self._store.async_load() or {}
        self._notify_start = stored.get("notify_start")

    @callback
    def async_start_notify_listener(self) -> None:
        entity_id = self._entry.data.get(CONF_NOTIFY_ENTITY)
        if entity_id:
            self._unsub_notify = async_track_state_change_event(
                self.hass, [entity_id], self._handle_notify
            )

    @callback
    def async_stop_notify_listener(self) -> None:
        if self._unsub_notify:
            self._unsub_notify()
            self._unsub_notify = None

    @callback
    def _handle_notify(self, event: Event) -> None:
        """Verarbeitet eine neue Benachrichtigung der Dexcom-G7-App."""
        new_state = event.data.get("new_state")
        if new_state is None or new_state.state in ("unknown", "unavailable"):
            return
        attrs = new_state.attributes
        if attrs.get("package") != LOG_PACKAGE:
            return

        raw_title = _clean(attrs.get("android.title"))
        raw_text = _clean(
            attrs.get("android.bigText") or attrs.get("android.text") or attrs.get("android.subText")
        )
        if raw_title is None and raw_text is None:
            return

        # Unwichtige Meldungen weder loggen noch auswerten
        if (raw_title or "").lower() in LOG_SKIP_TITLES:
            return

        if self._log_enabled:
            notif_id = attrs.get("id") or "0"
            line = (
                f"{dt_util.now().strftime('%Y-%m-%d %H:%M:%S')};{LOG_PACKAGE}_{notif_id};"
                f"{raw_title or 'Kein Titel'};{raw_text or 'Kein Text'}"
            )
            self.hass.async_add_executor_job(self._append_log, line)

        combined = f"{raw_title or ''} {raw_text or ''}".lower()
        if not any(k in combined for k in WARMUP_KEYWORDS):
            return

        # Sensorstart = Zeitpunkt der Meldung "Aufwaermphase abgeschlossen" minus 30 Minuten
        now = time.time()
        if any(k in combined for k in WARMUP_DONE_KEYWORDS):
            start = now - WARMUP_MINUTES * 60
        else:
            start = now

        if self._notify_start and abs(start - self._notify_start) < DUPLICATE_WINDOW_SECONDS:
            return

        self._notify_start = start
        self.hass.async_create_task(self._store.async_save({"notify_start": start}))
        self.hass.async_create_task(self.async_request_refresh())

    # ----- CSV-Log lesen -----

    def _read_sensor_start_from_log(self) -> float | None:
        """Sucht im CSV-Log die letzte 'Aufwaermphase abgeschlossen'-Meldung (laeuft im Executor)."""
        try:
            with open(self._log_path, encoding="utf-8") as fh:
                lines = fh.readlines()
        except OSError:
            return None
        for line in reversed(lines):
            parts = line.rstrip("\n").split(";", 3)
            if len(parts) < 3:
                continue
            title = parts[2].lower()
            if any(k in title for k in WARMUP_DONE_KEYWORDS) and any(
                k in title for k in ("aufwärm", "aufwaerm", "warmup", "warm-up")
            ):
                try:
                    done = dt_util.as_utc(
                        datetime.strptime(parts[0], "%Y-%m-%d %H:%M:%S").replace(
                            tzinfo=dt_util.get_default_time_zone()
                        )
                    )
                except ValueError:
                    continue
                return done.timestamp() - WARMUP_MINUTES * 60
        return None

    # ----- Datenabruf -----

    async def _fetch_stats(self, now: float) -> list[tuple[int, float]]:
        since_ms = int((now - 90 * 86400) * 1000)
        entries = await nightscout_get(
            self._session,
            self._base,
            self._auth,
            "/api/v1/entries/sgv.json",
            {"find[date][$gte]": since_ms, "count": 30000},
        )
        return [
            (int(e["date"]), float(e["sgv"]))
            for e in entries
            if "date" in e and e.get("sgv") is not None
        ]

    async def _async_update_data(self) -> dict[str, Any]:
        now = time.time()
        try:
            sgv = await nightscout_get(
                self._session, self._base, self._auth,
                "/api/v1/entries/sgv.json", {"count": 2},
            )
            devs = await nightscout_get(
                self._session, self._base, self._auth,
                "/api/v1/devicestatus.json", {"count": 1},
            )
            treats = await nightscout_get(
                self._session, self._base, self._auth,
                "/api/v1/treatments.json",
                {"find[eventType][$regex]": "^Sensor", "count": 1},
            )
        except NightscoutAuthError as err:
            raise UpdateFailed(f"Nightscout lehnt Zugangsdaten ab: {err}") from err
        except NightscoutConnectionError as err:
            raise UpdateFailed(f"Nightscout nicht erreichbar: {err}") from err

        # Statistik (90 Tage) nicht blockierend laden: der erste Wert kommt sofort
        if now - self._stats_ts > STATS_INTERVAL_SECONDS and not self._stats_loading:
            self._stats_loading = True
            self.hass.async_create_task(self._refresh_stats(now))

        # Sensorstart aus dem CSV-Log (laeuft im Executor, blockiert nicht)
        log_start = None
        if self._log_enabled:
            log_start = await self.hass.async_add_executor_job(self._read_sensor_start_from_log)
        self._log_sensor_start = log_start

        return self._build_data(sgv, devs, treats, now)

    async def _refresh_stats(self, now: float) -> None:
        try:
            self._stats = await self._fetch_stats(now)
            self._stats_ts = now
        except (NightscoutAuthError, NightscoutConnectionError) as err:
            _LOGGER.debug("Statistik konnte nicht geladen werden: %s", err)
        finally:
            self._stats_loading = False

    # ----- Berechnung -----

    def _build_data(
        self,
        sgv: list[dict[str, Any]],
        devs: list[dict[str, Any]],
        treats: list[dict[str, Any]],
        now: float,
    ) -> dict[str, Any]:
        cfg = self._entry.data
        very_low = cfg.get(CONF_VERY_LOW, DEFAULT_VERY_LOW)
        low = cfg.get(CONF_LOW, DEFAULT_LOW)
        high = cfg.get(CONF_HIGH, DEFAULT_HIGH)
        very_high = cfg.get(CONF_VERY_HIGH, DEFAULT_VERY_HIGH)
        now_ms = now * 1000
        data: dict[str, Any] = {
            "thr_very_low": very_low,
            "thr_low": low,
            "thr_high": high,
            "thr_very_high": very_high,
        }

        # Aktueller Wert, Trend, Alter, Delta, Zone
        if sgv:
            latest = sgv[0]
            value = _num(latest.get("sgv"))
            data["sgv"] = value
            direction = latest.get("direction")
            data["direction"] = TREND_DE.get(direction, direction)
            date_ms = latest.get("date")
            if date_ms:
                data["last_measurement"] = dt_util.utc_from_timestamp(date_ms / 1000)
                age_sec = max(0, int((now_ms - date_ms) / 1000))
                data["age_text"] = f"{age_sec // 60} min {age_sec % 60:02d} s"
            if value is not None:
                data["zone"] = ZONE_DE.get(_zone(value, very_low, low, high, very_high))
                if len(sgv) > 1:
                    previous = _num(sgv[1].get("sgv"))
                    if previous is not None:
                        data["delta"] = value - previous

        # Statistik (Mittelwerte, GMI, Zeit im Zielbereich)
        if self._stats:
            def avg(days: int) -> float | None:
                vals = [v for ts, v in self._stats if ts >= now_ms - days * DAY_MS]
                return round(sum(vals) / len(vals), 1) if vals else None

            data["avg_30"] = avg(30)
            data["avg_60"] = avg(60)
            data["avg_90"] = avg(90)

            mean_14 = avg(14)
            if mean_14 is not None:
                # GMI-Formel (Bergenstal 2018), Mittelwert der letzten 14 Tage
                data["gmi"] = round(3.31 + 0.02392 * mean_14, 2)

            start_today_ms = dt_util.start_of_local_day().timestamp() * 1000
            today = [v for ts, v in self._stats if ts >= start_today_ms]
            if today:
                in_range = sum(1 for v in today if low <= v <= high)
                data["tir_today"] = round(in_range / len(today) * 100, 1)

        # Loop: IOB, COB, Vorhersage, Akku
        if devs:
            dev = devs[0]
            loop = dev.get("loop") or {}
            data["iob"] = _num((loop.get("iob") or {}).get("iob"), 2)
            data["cob"] = _num((loop.get("cob") or {}).get("cob"), 1)
            predicted = loop.get("predicted") or {}
            values = predicted.get("values") or []
            # Loop liefert 5-Minuten-Schritte ab startDate: Index 3 = +15, 6 = +30 min
            data["pred_15"] = _num(values[3]) if len(values) > 3 else None
            data["pred_30"] = _num(values[6]) if len(values) > 6 else None
            data["battery"] = _num(dev.get("uploaderBattery"))

        # Sensor: neueste Quelle aus Nightscout-Treatment, Benachrichtigung oder CSV-Log
        ns_start = None
        if treats and treats[0].get("created_at"):
            ns_start = dt_util.parse_datetime(treats[0]["created_at"])
        notify_start = (
            dt_util.utc_from_timestamp(self._notify_start) if self._notify_start else None
        )
        log_start = (
            dt_util.utc_from_timestamp(self._log_sensor_start)
            if self._log_sensor_start
            else None
        )
        candidates = [c for c in (ns_start, notify_start, log_start) if c is not None]
        if candidates:
            start = dt_util.as_utc(max(candidates))
            end = start + timedelta(days=SENSOR_DAYS)
            data["sensor_start"] = start
            data["sensor_end"] = end
            grace_end = end + timedelta(hours=GRACE_HOURS)
            data["sensor_grace_end"] = grace_end
            remaining = int((grace_end - dt_util.utcnow()).total_seconds())
            data["grace_countdown"] = (
                f"{max(0, remaining) // 3600} h {max(0, remaining) % 3600 // 60:02d} min"
            )

        return data
