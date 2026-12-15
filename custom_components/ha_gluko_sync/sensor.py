"""Sensor-Plattform fuer ha-gluko-sync."""
from __future__ import annotations

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import GlukoSyncCoordinator

MG_DL = "mg/dL"
ZONE_OPTIONS = ["very_low", "low", "in_range", "high", "very_high"]
DIAG = EntityCategory.DIAGNOSTIC
MEAS = SensorStateClass.MEASUREMENT

SENSORS: tuple[SensorEntityDescription, ...] = (
    # Glukose
    SensorEntityDescription(key="sgv", name="Glukose", native_unit_of_measurement=MG_DL, state_class=MEAS, icon="mdi:diabetes"),
    SensorEntityDescription(key="direction", name="Glukose Trend", icon="mdi:trending-up"),
    SensorEntityDescription(key="delta", name="Glukose Änderung +/-", native_unit_of_measurement=MG_DL, state_class=MEAS, icon="mdi:swap-vertical"),
    SensorEntityDescription(key="zone", name="Zone", device_class=SensorDeviceClass.ENUM, options=ZONE_OPTIONS, icon="mdi:target"),
    SensorEntityDescription(key="age_min", name="Dauer seit letzter Messung", native_unit_of_measurement="min", state_class=MEAS, icon="mdi:clock-outline"),
    SensorEntityDescription(key="last_measurement", name="Letzte Messung", device_class=SensorDeviceClass.TIMESTAMP),
    SensorEntityDescription(key="tir_today", name="Zeit im Zielbereich heute", native_unit_of_measurement="%", state_class=MEAS, icon="mdi:bullseye-arrow"),
    SensorEntityDescription(key="gmi", name="Relative GMI", native_unit_of_measurement="%", state_class=MEAS, icon="mdi:percent"),
    SensorEntityDescription(key="avg_30", name="Zucker 30 Tage", native_unit_of_measurement=MG_DL, state_class=MEAS, icon="mdi:chart-line"),
    SensorEntityDescription(key="avg_60", name="Zucker 60 Tage", native_unit_of_measurement=MG_DL, state_class=MEAS, icon="mdi:chart-line"),
    SensorEntityDescription(key="avg_90", name="Zucker 90 Tage", native_unit_of_measurement=MG_DL, state_class=MEAS, icon="mdi:chart-line"),
    SensorEntityDescription(key="pred_15", name="Vorhersage in 15 Minuten", native_unit_of_measurement=MG_DL, state_class=MEAS, icon="mdi:crystal-ball"),
    SensorEntityDescription(key="pred_30", name="Vorhersage in 30 Minuten", native_unit_of_measurement=MG_DL, state_class=MEAS, icon="mdi:crystal-ball"),
    # Loop
    SensorEntityDescription(key="iob", name="Insulin on Board (IOB)", native_unit_of_measurement="U", state_class=MEAS, icon="mdi:needle"),
    SensorEntityDescription(key="cob", name="Carbs on Board (COB)", native_unit_of_measurement="g", state_class=MEAS, icon="mdi:food-apple"),
    SensorEntityDescription(key="battery", name="Uploader Akku", native_unit_of_measurement="%", device_class=SensorDeviceClass.BATTERY, state_class=MEAS),
    # Dexcom-G7-Sensor
    SensorEntityDescription(key="sensor_start", name="Sensor Start", device_class=SensorDeviceClass.TIMESTAMP, icon="mdi:play-circle-outline"),
    SensorEntityDescription(key="sensor_grace_end", name="Sensor 12-stündige Karenzzeit Ende", device_class=SensorDeviceClass.TIMESTAMP, icon="mdi:timer-sand"),
    SensorEntityDescription(key="sensor_end", name="Sensor Ende", device_class=SensorDeviceClass.TIMESTAMP, icon="mdi:stop-circle-outline"),
    SensorEntityDescription(key="sensor_day", name="Sensortag", native_unit_of_measurement="d", state_class=MEAS, icon="mdi:calendar-today"),
    # Diagnose: Grenzwerte
    SensorEntityDescription(key="thr_very_high", name="Grenze sehr hoch", native_unit_of_measurement=MG_DL, entity_category=DIAG, icon="mdi:arrow-up-bold"),
    SensorEntityDescription(key="thr_high", name="Grenze hoch", native_unit_of_measurement=MG_DL, entity_category=DIAG, icon="mdi:arrow-up"),
    SensorEntityDescription(key="thr_low", name="Grenze niedrig", native_unit_of_measurement=MG_DL, entity_category=DIAG, icon="mdi:arrow-down"),
    SensorEntityDescription(key="thr_very_low", name="Grenze sehr niedrig", native_unit_of_measurement=MG_DL, entity_category=DIAG, icon="mdi:arrow-down-bold"),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator: GlukoSyncCoordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities(GlukoSyncSensor(coordinator, entry, desc) for desc in SENSORS)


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

    @property
    def native_value(self):
        if not self.coordinator.data:
            return None
        return self.coordinator.data.get(self.entity_description.key)
