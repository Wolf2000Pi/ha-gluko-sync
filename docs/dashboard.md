# Dashboard-Karten für ha-gluko-sync

Diese Karten zeigen Glukosewert, Verlauf, Sensorstatus und Statistik. IOB, COB und Akku sind bewusst nicht enthalten.

## Vorschau

| Glukoseverlauf | Sensorstatus | Statistik |
|---|---|---|
| ![Glukoseverlauf](images/glukose.png) | ![Sensorstatus](images/sensor.png) | ![Statistik](images/statistik.png) |

Gesamtansicht als vertical-stack:

![Gesamtansicht](images/gesamt.png)

## Voraussetzungen

1. **mini-graph-card** über HACS installieren: *HACS > Frontend > Suche nach "mini-graph-card" > Herunterladen*. Danach Browser neu laden.
2. ha-gluko-sync ist eingerichtet und die Sensoren sind vorhanden.

## Entity-IDs

Die Entity-IDs ergeben sich aus den Sensornamen. Prüfe sie unter *Einstellungen > Geräte & Dienste > ha-gluko-sync*. Weichen sie ab, ersetze sie in den Karten.

| Anzeige | Entity-ID |
|---|---|
| Glukose | `sensor.ha_gluko_sync_glukose` |
| Glukose Trend | `sensor.ha_gluko_sync_glukose_trend` |
| Zone | `sensor.ha_gluko_sync_zone` |
| Letzte Messung | `sensor.ha_gluko_sync_letzte_messung` |
| Zeit im Zielbereich heute | `sensor.ha_gluko_sync_zeit_im_zielbereich_heute` |
| Relative GMI | `sensor.ha_gluko_sync_relative_gmi` |
| Zucker 30 Tage | `sensor.ha_gluko_sync_zucker_30_tage` |
| Zucker 60 Tage | `sensor.ha_gluko_sync_zucker_60_tage` |
| Zucker 90 Tage | `sensor.ha_gluko_sync_zucker_90_tage` |
| Sensor Start | `sensor.ha_gluko_sync_sensor_start` |
| Sensor Ende (verbleibend) | `sensor.ha_gluko_sync_sensor_ende_verbleibend` |
| Karenzzeit Countdown | `sensor.ha_gluko_sync_sensor_12_stundige_karenzzeit_countdown` |

Hinweis: Die Entity-ID von "Letzte Messung vor" heißt `letzte_messung_vor`. Der Anzeigename ist "Letzte Messung vor" und wird im Dashboard nur umbenannt.

## Karte 1: Glukoseverlauf (mini-graph-card)

```yaml
type: custom:mini-graph-card
animate: true
entities:
  - entity: sensor.ha_gluko_sync_glukose
    name: Dexcom G7
  - entity: sensor.ha_gluko_sync_glukose_trend
    show_graph: false
    show_state: true
    state_map:
      - value: Stark steigend
        label: ⇈
      - value: Steigend
        label: ↑
      - value: Leicht steigend
        label: ⬈
      - value: Gleichbleibend
        label: →
      - value: Leicht fallend
        label: ⬊
      - value: Fallend
        label: ↓
      - value: Stark fallend
        label: ⇊
      - value: Kein Trend
        label: '-'
      - value: Nicht berechenbar
        label: '?'
      - value: Änderung zu schnell
        label: '!'
smoothing: true
hours_to_show: 24
line_width: 3
points_per_hour: 12
hour24: true
show:
  graph: line
  labels: false
  state: true
  name: true
  icon: false
  extrema: true
  average: true
  fill: false
color_thresholds:
  - color: '#8B0000'
    value: 0
  - color: '#FF0000'
    value: 54
  - color: '#0DA035'
    value: 72
  - color: '#E0B400'
    value: 180
  - color: '#FF0000'
    value: 250
color_thresholds_transition: hard
decimals: 0
icon: mdi:diabetes
lower_bound: 27
upper_bound: 360
```

Hinweis: `~` in YAML bedeutet "leer" (null). Mit `~70` und `~250` wären die Grenzen nicht gesetzt. Deshalb stehen hier Zahlen ohne `~`.

## Karte 2: Sensorstatus (entities)

```yaml
type: entities
title: Dexcom G7 Sensor
entities:
  - entity: sensor.ha_gluko_sync_letzte_messung
    name: Letzte Messung
  - entity: sensor.ha_gluko_sync_sensor_start
    name: Sensor Start
  - entity: sensor.ha_gluko_sync_sensor_ende_verbleibend
    name: Sensor Ende (verbleibend)
  - entity: sensor.ha_gluko_sync_sensor_12_stundige_karenzzeit_countdown
    name: Karenzzeit Countdown
```

"Letzte Messung" und "Karenzzeit Countdown" aktualisieren sich alle 5 Sekunden.

## Karte 3: Statistik (glance)

```yaml
type: glance
title: Statistik
columns: 3
show_state: true
entities:
  - entity: sensor.ha_gluko_sync_zone
    name: Zone
  - entity: sensor.ha_gluko_sync_zeit_im_zielbereich_heute
    name: Im Ziel heute
  - entity: sensor.ha_gluko_sync_relative_gmi
    name: GMI
  - entity: sensor.ha_gluko_sync_zucker_30_tage
    name: 30 Tage
  - entity: sensor.ha_gluko_sync_zucker_60_tage
    name: 60 Tage
  - entity: sensor.ha_gluko_sync_zucker_90_tage
    name: 90 Tage
```

Die Zone zeigt Werte wie `Im Zielbereich`, `Hoch`, `Niedrig`, `Sehr hoch`, `Sehr niedrig`.

## Alle drei Karten zusammen

Als eine Karte im Dashboard (*Bearbeiten > Karte hinzufügen > Manuell*):

```yaml
type: vertical-stack
cards:
  - type: custom:mini-graph-card
    animate: true
    height: 110
    font_size: 115
    entities:
      - entity: sensor.ha_gluko_sync_glukose
        name: Dexcom G7
      - entity: sensor.ha_gluko_sync_glukose_trend
        show_graph: false
        show_state: true
        state_map:
          - value: Stark steigend
            label: ⇈
          - value: Steigend
            label: ↑
          - value: Leicht steigend
            label: ⬈
          - value: Gleichbleibend
            label: →
          - value: Leicht fallend
            label: ⬊
          - value: Fallend
            label: ↓
          - value: Stark fallend
            label: ⇊
          - value: Kein Trend
            label: '-'
          - value: Nicht berechenbar
            label: '?'
          - value: Änderung zu schnell
            label: '!'
    smoothing: true
    hours_to_show: 24
    line_width: 4
    points_per_hour: 12
    hour24: true
    show:
      graph: line
      labels: false
      state: true
      name: true
      icon: false
      extrema: true
      average: true
      fill: false
    color_thresholds:
      - color: '#8B0000'
        value: 0
      - color: '#FF0000'
        value: 54
      - color: '#0DA035'
        value: 72
      - color: '#E0B400'
        value: 180
      - color: '#FF0000'
        value: 250
    color_thresholds_transition: hard
    decimals: 0
    icon: mdi:diabetes
    lower_bound: 27
    upper_bound: 360
  - type: entities
    entities:
      - entity: sensor.ha_gluko_sync_letzte_messung
        name: Letzte Messung
      - entity: sensor.ha_gluko_sync_sensor_start
        name: Sensor Start
      - entity: sensor.ha_gluko_sync_sensor_ende_verbleibend
        name: Sensor Ende in
      - entity: sensor.ha_gluko_sync_sensor_12_stundige_karenzzeit_countdown
        name: Karenzzeit Countdown
  - type: glance
    columns: 3
    show_state: true
    entities:
      - entity: sensor.ha_gluko_sync_zone
        name: Zone
      - entity: sensor.ha_gluko_sync_zeit_im_zielbereich_heute
        name: Im Ziel heute
      - entity: sensor.ha_gluko_sync_relative_gmi
        name: GMI
      - entity: sensor.ha_gluko_sync_zucker_30_tage
        name: 30 Tage
      - entity: sensor.ha_gluko_sync_zucker_60_tage
        name: 60 Tage
      - entity: sensor.ha_gluko_sync_zucker_90_tage
        name: 90 Tage
```

## Hinweise

- **Karenzzeit Countdown:** Zeigt bis zum Sensor Ende 12 h. Danach zählt er bis zum Ende der Karenzzeit herunter.
- **Sensor Start:** Kommt aus dem CSV-Log, sobald die Meldung "Aufwärmphase abgeschlossen" vorhanden ist.
- **Verlauf:** mini-graph-card liest die Historie aus dem Recorder. Der Verlauf erscheint, sobald die Integration Werte gespeichert hat.
- Die Karten sind nur Anzeige. Entscheidungen zur Insulindosierung trifft du anhand deines Geräts und ärztlicher Anweisung.
