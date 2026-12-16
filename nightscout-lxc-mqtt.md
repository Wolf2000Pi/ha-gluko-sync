## Nightscout-LXC mit MQTT

### 1. LXC-Container auf Proxmox erstellen
```bash
bash -c "$(curl -fsSL https://raw.githubusercontent.com/community-scripts/ProxmoxVE/main/ct/nightscout.sh)"
```

### 2. Abhängigkeiten im LXC installieren
```bash
apt update && apt install -y python3-requests python3-paho-mqtt
```

### 3. Nightscout-Konfiguration anpassen
Bearbeite die Konfigurationsdatei mit `nano /opt/nightscout/my.env`:

```ini
MONGO_CONNECTION=mongodb://127.0.0.1:27017/nightscout
BASE_URL=http://localhost:1337
API_SECRET=                    # Auslesen mit: cat /root/nightscout.creds
DISPLAY_UNITS=mg/dl
ENABLE=careportal basal dbsize rawbg iob cob bwp cage sage iage connect

# Erinnerungen für Sensorwechsel aktivieren:
SAGE_ENABLE_ALERTS=true
SAGE_INFO=216
SAGE_WARN=240
SAGE_URGENT=250

INSECURE_USE_HTTP=true
CONNECT_SOURCE=dexcomshare
CONNECT_SHARE_ACCOUNT_NAME=von Dexcom
CONNECT_SHARE_PASSWORD=von Dexcom
CONNECT_SHARE_REGION=ous
TZ=Europe/Vienna
TIME_FORMAT=24
LANGUAGE=de
```

### 4. Access Token in Nightscout erstellen
- Öffne dein Nightscout-Webinterface und gehe oben rechts ins Menü auf **Admin Tools**.
- Klicke unter **Subjects** auf **Add New Subject**.
- Vergib einen Namen (z. B. `mqtt-reader`) und wähle die Rolle `readable`.
- Speichere und kopiere den generierten Access Token (z. B. `mqtt-reader-1234567890abcdef`).

### 5. MQTT-Bridge-Skript anlegen
Erstelle das Skript unter `nano /opt/ns_to_mqtt.py`:

```python
import time
import json
import requests
import paho.mqtt.client as mqtt

# --- KONFIGURATION ---
NS_URL = "http://192.168.0.1:1337"          # IP des Nightscout-LXC
NS_TOKEN = "mqtt-reader-9efb543599bce1de"   # Aus Nightscout Admin Tools
MQTT_BROKER = "xxxxxxxxxxxxxx"              # IP des Home Assistant / MQTT Brokers
MQTT_PORT = 1883
MQTT_USER = "xxxxxx"
MQTT_PASS = "xxxxx"
INTERVAL = 60                               # Abfrage alle 60 Sekunden
SENSOR_MAX_HOURS = 240                      # Maximale Sensorlaufzeit in Stunden (10 Tage = 240h)
# ---------------------

client = mqtt.Client()
client.username_pw_set(MQTT_USER, MQTT_PASS)

DEVICE_INFO = {
    "identifiers": ["nightscout_lxc_bridge"],
    "name": "Nightscout",
    "model": "Dexcom / Nightscout Monitor",
    "manufacturer": "Nightscout"
}

SENSORS = {
    "sgv": {"name": "Blutzucker", "unit": "mg/dL", "class": "blood_glucose_concentration", "icon": "mdi:diabetes"},
    "direction": {"name": "Trend", "unit": None, "class": None, "icon": "mdi:trending-up"},
    "sgv_age": {"name": "Dauer seit letzter Messung", "unit": "min", "class": "duration", "icon": "mdi:clock-outline"},
    "sage": {"name": "Sensor-Alter (SAGE)", "unit": "h", "class": "duration", "icon": "mdi:calendar-clock"},
    "sage_remaining": {"name": "Sensor Restlaufzeit", "unit": "h", "class": "duration", "icon": "mdi:timer-sand"},
    "cage": {"name": "Katheter-Alter (CAGE)", "unit": "h", "class": "duration", "icon": "mdi:needle"},
    "iage": {"name": "Insulin-Alter (IAGE)", "unit": "h", "class": "duration", "icon": "mdi:water-percent"},
    "iob": {"name": "Insulin on Board (IOB)", "unit": "U", "class": None, "icon": "mdi:insulin"},
    "cob": {"name": "Carbs on Board (COB)", "unit": "g", "class": None, "icon": "mdi:food-apple"},
    "battery": {"name": "Uploader Akku", "unit": "%", "class": "battery", "icon": None}
}

def send_discovery():
    for key, cfg in SENSORS.items():
        topic = f"homeassistant/sensor/nightscout_{key}/config"
        payload = {
            "name": cfg["name"],
            "state_topic": f"nightscout/sensor/{key}",
            "unique_id": f"ns_mqtt_{key}",
            "device": DEVICE_INFO
        }
        if cfg["unit"]:
            payload["unit_of_measurement"] = cfg["unit"]
        if cfg["class"]:
            payload["device_class"] = cfg["class"]
        if cfg["icon"]:
            payload["icon"] = cfg["icon"]
        client.publish(topic, json.dumps(payload), retain=True)

def fetch_and_publish():
    headers = {"API-SECRET": NS_TOKEN} if "-" not in NS_TOKEN else {}
    params = {"token": NS_TOKEN} if "-" in NS_TOKEN else {}

    # 1. Blutzucker, Trend & Dauer seit letzter Messung
    sgv_params = params.copy()
    sgv_params["count"] = 1
    r_sgv = requests.get(f"{NS_URL}/api/v1/entries/sgv.json", params=sgv_params, headers=headers, timeout=10).json()
    if r_sgv:
        entry = r_sgv[0]
        client.publish("nightscout/sensor/sgv", entry.get("sgv"), retain=True)
        client.publish("nightscout/sensor/direction", entry.get("direction"), retain=True)
        if "date" in entry:
            age_min = round((time.time() * 1000 - entry["date"]) / 60000, 1)
            client.publish("nightscout/sensor/sgv_age", max(0, age_min), retain=True)

    # 2. SAGE, CAGE & IAGE direkt aus der Nightscout Properties-API
    r_props = requests.get(f"{NS_URL}/api/v2/properties/sage,cage,iage", params=params, headers=headers, timeout=10).json()
    if r_props:
        # SAGE (Sensor Age)
        sage_hours = r_props.get("sage", {}).get("Sensor Start", {}).get("hours") or r_props.get("sage", {}).get("Sensor Change", {}).get("hours")
        if sage_hours is not None:
            client.publish("nightscout/sensor/sage", round(float(sage_hours), 1), retain=True)
            remaining = max(0, round(SENSOR_MAX_HOURS - float(sage_hours), 1))
            client.publish("nightscout/sensor/sage_remaining", remaining, retain=True)

        # CAGE (Cannula Age)
        cage_hours = r_props.get("cage", {}).get("hours")
        if cage_hours is not None:
            client.publish("nightscout/sensor/cage", round(float(cage_hours), 1), retain=True)

        # IAGE (Insulin Age)
        iage_hours = r_props.get("iage", {}).get("hours")
        if iage_hours is not None:
            client.publish("nightscout/sensor/iage", round(float(iage_hours), 1), retain=True)

    # 3. IOB, COB & Akku
    r_dev = requests.get(f"{NS_URL}/api/v1/devicestatus.json", params=sgv_params, headers=headers, timeout=10).json()
    if r_dev:
        dev = r_dev[0]
        iob = dev.get("openaps", {}).get("iob", {}).get("iob") or dev.get("loop", {}).get("iob", {}).get("iob") or dev.get("pump", {}).get("iob", {}).get("bolusiob", 0)
        cob = dev.get("openaps", {}).get("suggested", {}).get("COB") or dev.get("loop", {}).get("cob", {}).get("cob", 0)
        bat = dev.get("uploaderBattery")

        client.publish("nightscout/sensor/iob", round(float(iob), 2), retain=True)
        client.publish("nightscout/sensor/cob", round(float(cob), 1), retain=True)
        if bat is not None:
            client.publish("nightscout/sensor/battery", bat, retain=True)

client.connect(MQTT_BROKER, MQTT_PORT, 60)
client.loop_start()
send_discovery()

while True:
    try:
        fetch_and_publish()
    except Exception as e:
        print(f"Fehler: {e}")
    time.sleep(INTERVAL)
```

### 6. Systemd-Service einrichten
1. Service-Datei anlegen mit `nano /etc/systemd/system/ns-mqtt.service`:
```ini
[Unit]
Description=Nightscout to Home Assistant MQTT Bridge
After=network.target

[Service]
ExecStart=/usr/bin/python3 /opt/ns_to_mqtt.py
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
```

2. Dienst aktivieren und starten:
```bash
systemctl daemon-reload
systemctl enable --now ns-mqtt.service
```
• Öffne dein Nightscout-Webinterface und gehe oben rechts ins Menü auf Admin Tools.

• Klicke unter Subjects auf Add New Subject.

• Vergib einen Namen (z. B. mqtt-reader) und wähle die Rolle readable.

• Speichere und kopiere den generierten Access Token (sieht z. B. so aus: mqtt-reader-1234567890abcdef).

