"""Konstanten fuer ha-gluko-sync."""
from __future__ import annotations

DOMAIN = "ha_gluko_sync"

CONF_URL = "url"
CONF_AUTH = "auth"
CONF_NOTIFY_ENTITY = "notify_entity"
CONF_VERY_LOW = "very_low"
CONF_LOW = "low"
CONF_HIGH = "high"
CONF_VERY_HIGH = "very_high"
CONF_LOG_ENABLED = "log_enabled"
CONF_LOG_PATH = "log_path"

DEFAULT_LOG_PATH = "www/dexcom_logs.csv"
LOG_PACKAGE = "com.dexcom.g7"

DEFAULT_VERY_LOW = 54
DEFAULT_LOW = 70
DEFAULT_HIGH = 180
DEFAULT_VERY_HIGH = 250

SCAN_INTERVAL_SECONDS = 60
STATS_INTERVAL_SECONDS = 900  # 90-Tage-Statistik alle 15 Minuten neu laden

# Dexcom G7: 10 Tage Laufzeit + 12 Stunden Karenzzeit, 30 Minuten Aufwaermphase
SENSOR_DAYS = 10
GRACE_HOURS = 12
WARMUP_MINUTES = 30

# Benachrichtigungs-Erkennung (Companion-App "Letzte Benachrichtigung")
WARMUP_KEYWORDS = ("aufwärm", "aufwaerm", "warmup", "warm-up", "gestartet")
WARMUP_DONE_KEYWORDS = ("abgeschlossen", "complete", "finished")
DUPLICATE_WINDOW_SECONDS = 7200

STORE_VERSION = 1
