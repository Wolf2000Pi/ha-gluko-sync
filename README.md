# ha-gluko-sync

Home-Assistant-Integration, die Glukosedaten aus einer Nightscout-Instanz liest und als Sensoren bereitstellt. Ausgelegt für Dexcom G7 mit Loop.

## Funktionen

- Aktueller Glukosewert, Trend, Änderung +/- und Zone (sehr niedrig bis sehr hoch)
- Dauer seit letzter Messung
- Zeit im Zielbereich heute, Relative GMI, Mittelwerte 30/60/90 Tage
- Vorhersage in 15 und 30 Minuten (nur mit Loop, `predicted`-Daten)
- IOB, COB, Akkustand des Uploaders
- Sensorstart, 12-stündige Karenzzeit, Sensorende, Sensortag
- Grenzwerte als Diagnose-Entitäten

## Voraussetzung
## Nightscout-LXC mit MQTT
```
bash -c "$(curl -fsSL https://raw.githubusercontent.com/community-scripts/ProxmoxVE/main/ct/nightscout.sh)"
```
nano /opt/ns_to_mqtt.py
```
# --- KONFIGURATION ---
NS_URL = "http://192.168.0.1:1337" # IP von Nightscout-LXC
NS_TOKEN = "mqttreader-9efb543599bce1de"  # Aus Nightscout Admin Tools
MQTT_BROKER = "xxxxxxxxxxxxxx"     # IP deines Home Assistant / MQTT Brokers
MQTT_PORT = 1883
MQTT_USER = "xxxxxx"
MQTT_PASS = "xxxxx"
INTERVAL = 60                     # Abfrage alle 60 Sekunden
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
apt update && apt install -y python3-requests python3-paho-mqtt
```


## Installation über HACS

1. HACS öffnen, dann **Integrationen > ⋮ > Benutzerdefinierte Repositories**.
2. URL `https://github.com/Wolf2000Pi/ha-gluko-sync` eintragen, Kategorie **Integration**.
3. ha-gluko-sync installieren und Home Assistant neu starten.

Manuell: Ordner `custom_components/ha_gluko_sync` nach `config/custom_components/` kopieren.

## Einrichtung

1. **Einstellungen > Geräte & Dienste > Integration hinzufügen > ha-gluko-sync**
2. Nightscout-URL eingeben, z. B. `http://192.168.178.110:1337`.
3. Optional: API-Secret oder Subject-Token (Format `name-hash`, z. B. `mqtt-reader-1234abcd`). Das Token erzeugst du unter Nightscout **Admin Tools > Subjects** mit der Rolle `readable`.
4. Optional: Benachrichtigungssensor der Companion-App (`sensor.<handy>_last_notification`) für die Sensorstart-Erkennung.
5. Grenzwerte in mg/dL anpassen. Standard: 54 / 70 / 180 / 250.

## Sensorstart-Erkennung

Der Sensorstart wird aus zwei Quellen ermittelt. Es gilt der jeweils neuere Zeitpunkt:

- Nightscout-Treatment vom Typ `Sensor Change`
- Android-Benachrichtigung der Dexcom-G7-App über die Companion-App. Erkannt werden Meldungen mit *Aufwärm*, *Warmup* oder *gestartet*. Bei *abgeschlossen* wird der Start 30 Minuten zurückgerechnet.

Die Companion-App muss dafür unter *Einstellungen > Companion-App > Sensoren verwalten* den Sensor *Letzte Benachrichtigung* aktiviert haben, und `com.dexcom.g7` muss in der Zulassungsliste stehen.

Laufzeit: 10 Tage plus 12 Stunden Karenzzeit.

## Hinweise

- Vorhersagen (`pred_15`, `pred_30`) stehen nur zur Verfügung, wenn Loop `predicted`-Werte hochlädt. Die Indizes gehen von 5-Minuten-Schritten aus und sind noch nicht gegen echte Daten geprüft.
- Die Integration liest nur. Es werden keine Daten nach Nightscout geschrieben.
- Keine medizinische Anwendung. Entscheidungen über Insulin immer anhand offizieller Geräte und ärztlicher Anweisung treffen.

## Entwicklung

Die Workflows `hassfest` und `validate` (HACS) laufen bei jedem Push und Pull Request.

## Lizenz

Siehe [LICENSE](LICENSE).
