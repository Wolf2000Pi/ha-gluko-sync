"""Sensor-Plattform fuer ha-gluko-sync."""
from __future__ import annotations

from datetime import datetime, timedelta

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.event import async_track_time_interval
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.util import dt as dt_util

from .const import DOMAIN
from .coordinator import GlukoSyncCoordinator

MG_DL = "mg/dL"
DIAG = EntityCategory.DIAGNOSTIC
MEAS = SensorStateClass.MEASUREMENT
LIVE_INTERVAL = timedelta(seconds=5)

# Diese Sensoren werden alle 5 Sekunden neu berechnet (zeitabhaengige Anzeige)
LIVE_KEYS = {"age_text", "sensor_end_text", "grace_countdown"}

SENSORS: tuple[SensorEntityDescription, ...] = (
    # Glukose
    SensorEntityDescription(key="sgv", name="Glukose", native_unit_of_measurement=MG_DL, state_class=MEAS, icon="mdi:diabetes"),
    SensorEntityDescription(key="direction", name="Glukose Trend", icon="mdi:trending-up"),
    SensorEntityDescription(key="delta", name="Glukose Änderung +/-", native_unit_of_measurement=MG_DL, state_class=MEAS, icon="mdi:swap-vertical"),
    SensorEntityDescription(key="zone", name="Zone", icon="mdi:target"),
    SensorEntityDescription(key="age_text", name="Letzte Messung vor", icon="mdi:clock-outline"),
    SensorEntityDescription(key="last_measurement", name="Letzte Messung", device_class=SensorDeviceClass.TIMESTAMP),
    SensorEntityDescription(key="tir_today", name="Zeit im Zielbereich heute", native_unit_of_measurement="%", state_class=MEAS, icon="mdi:bullseye-arrow"),
    SensorEntityDescription(key="gmi", name="Relative GMI", native_unit_of_measurement="%", state_class=MEAS, icon="mdi:percent"),
    SensorEntityDescription(key="avg_30", name="Zucker 30 Tage", native_unit_of_measurement=MG_DL, state_class=MEAS, icon="mdi:chart-line"),
    SensorEntityDescription(key="avg_60", name="Zucker 60 Tage", native_unit_of_measurement=MG_DL, state_class=MEAS, icon="mdi:chart-line"),
    SensorEntityDescription(key="avg_90", name="Zucker 90 Tage", native_unit_of_measurement=MG_DL, state_class=MEAS, icon="mdi:chart-line"),
    # Loop (optional, Auswahl beim Einrichten)
    SensorEntityDescription(key="iob", name="Insulin an Bord (IOB)", native_unit_of_measurement="U", state_class=MEAS, icon="mdi:needle"),
    SensorEntityDescription(key="cob", name="Kohlenhydrate an Bord (COB)", native_unit_of_measurement="g", state_class=MEAS, icon="mdi:food-apple"),
    SensorEntityDescription(key="battery", name="Uploader-Akku", native_unit_of_measurement="%", device_class=SensorDeviceClass.BATTERY, state_class=MEAS),
    # Dexcom-G7-Sensor
    SensorEntityDescription(key="sensor_start", name="Sensor Start", device_class=SensorDeviceClass.TIMESTAMP, icon="mdi:play-circle-outline"),
    SensorEntityDescription(key="sensor_end_text", name="Sensor Ende (verbleibend)", icon="mdi:stop-circle-outline"),
    SensorEntityDescription(key="grace_countdown", name="Sensor 12-stündige Karenzzeit Countdown", icon="mdi:timer-sand"),
    # Diagnose: Grenzwerte
    SensorEntityDescription(key="thr_very_high", name="Grenze sehr hoch", native_unit_of_measurement=MG_DL, entity_category=DIAG, icon="mdi:arrow-up-bold"),
    SensorEntityDescription(key="thr_high", name="Grenze hoch", native_unit_of_measurement=MG_DL, entity_category=DIAG, icon="mdi:arrow-up"),
    SensorEntityDescription(key="thr_low", name="Grenze niedrig", native_unit_of_measurement=MG_DL, entity_category=DIAG, icon="mdi:arrow-down"),
    SensorEntityDescription(key="thr_very_low", name="Grenze sehr niedrig", native_unit_of_measurement=MG_DL, entity_category=DIAG, icon="mdi:arrow-down-bold"),
)


def _fmt_duration(seconds: float) -> str:
    """Formatiert Sekunden: unter 1 h 'M min SS s', darunter 'X h YY min', ab 1 Tag 'X Tage Y h'."""
    seconds = max(0, int(seconds))
    days, rest = divmod(seconds, 86400)
    hours, rest = divmod(rest, 3600)
    minutes, secs = divmod(rest, 60)
    if days:
        return f"{days} Tage {hours} h"
    if hours:
        return f"{hours} h {minutes:02d} min"
    return f"{minutes} min {secs:02d} s"


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator: GlukoSyncCoordinator = hass.data[DOMAIN][entry.entry_id]
    enabled = set(entry.options.get("sensors", entry.data.get("sensors", [])))
    entities = []
    for desc in SENSORS:
        # Loop-Werte (IOB, COB, Akku) nur, wenn beim Einrichten gewaehlt
        if desc.key in ("iob", "cob", "battery") and desc.key not in enabled:
            continue
        entities.append(GlukoSyncSensor(coordinator, entry, desc))
    async_add_entities(entities)


class GlukoSyncSensor(CoordinatorEntity[GlukoSyncCoordinator], SensorEntity):
    """Ein Sensor, dessen Wert aus den Koordinatordaten gelesen wird."""

    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: GlukoSyncCoordinator,
        entry: ConfigEntry,
        description: SensorEntityDescription,
    ) -> None:
        super().__init__(coordinator)
        self.entity_description = description
        self._attr_unique_id = f"{entry.entry_id}_{description.key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name="ha-gluko-sync",
            manufacturer="Nightscout",
            model="Dexcom G7 / Loop",
        )

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        if self.entity_description.key in LIVE_KEYS:
            self.async_on_remove(
                async_track_time_interval(self.hass, self._tick, LIVE_INTERVAL)
            )

    @callback
    def _tick(self, _now) -> None:
        self.async_write_ha_state()

    @property
    def native_value(self):
        key = self.entity_description.key
        data = self.coordinator.data or {}
        now = dt_util.utcnow()

        if key == "age_text":
            last = data.get("last_measurement")
            if not last:
                return None
            return _fmt_duration((now - last).total_seconds())
        if key == "sensor_end_text":
            end = data.get("sensor_end")
            if not end:
                return None
            remaining = (end - now).total_seconds()
            if remaining <= 0:
                return "abgelaufen"
            return _fmt_duration(remaining)
        if key == "grace_countdown":
            end = data.get("sensor_end")
            if not end:
                return None
            # Vor Sensor Ende: volle Karenzzeit (12 h). Danach: Countdown bis Karenz-Ende.
            grace_end = data.get("sensor_grace_end")
            if now < end:
                return _fmt_duration(12 * 3600)
            if not grace_end:
                return None
            return _fmt_duration((grace_end - now).total_seconds())

        return data.get(key)
