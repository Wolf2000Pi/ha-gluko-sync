<p align="center">
  <img src="assets/logo.svg" alt="ha-gluko-sync" height="58">
</p>
# ha-gluko-sync

Home-Assistant-Integration, die Glukosedaten aus einer Nightscout-Instanz liest und als Sensoren bereitstellt. Ausgelegt für Dexcom G7 mit Loop.

[![Open your Home Assistant instance and open a repository inside the Home Assistant Community Store.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=Wolf2000PI&repository=ha-gluko-sync&category=integration)

[![GitHub Release](https://img.shields.io/github/v/release/Wolf2000Pi/ha-gluko-sync)](https://github.com/Wolf2000Pi/ha-gluko-sync/releases)
[![GitHub Pre-Release](https://img.shields.io/github/v/release/Wolf2000Pi/Ha-Homymiles-Battery?include_prereleases&label=pre-release)](https://github.com/Wolf2000Pi/ha-gluko-sync/releases)
[![HACS Custom](https://img.shields.io/badge/HACS-Custom-41BDF5.svg)](https://github.com/hacs/integration)
[![Downloads](https://img.shields.io/github/downloads/Wolf2000Pi/ha-gluko-sync/total)](https://github.com/Wolf2000Pi/ha-gluko-sync/releases)

## Funktionen

- Aktueller Glukosewert, Trend, Änderung +/- und Zone (sehr niedrig bis sehr hoch)
- Letzte Messung vor (Minuten und Sekunden, aktualisiert alle 5 Sekunden)
- Zeit im Zielbereich heute, Relative GMI, Mittelwerte 30/60/90 Tage
- Optional: IOB, COB und Uploader-Akku (beim Einrichten wählbar)
- Sensorstart, Sensor Ende (verbleibende Tage) und Countdown der 12-stündigen Karenzzeit
- Grenzwerte als Diagnose-Entitäten
- Dashboard-Karten: siehe [docs/dashboard.md](docs/dashboard.md)

## Voraussetzung

Nightscout-LXC mit MQTT: [Anleitung](./nightscout-lxc-mqtt.md)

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
