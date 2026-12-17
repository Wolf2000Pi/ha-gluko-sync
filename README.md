<p align="center">
  <img src="assets/logo.svg" alt="ha-gluko-sync" height="58">
</p>
# ha-gluko-sync

Home Assistant integration that reads glucose data from a Nightscout instance and exposes it as sensors. Built for Dexcom G7 with Loop.

Deutsche Version: [README.de.md](README.de.md)

[![Open your Home Assistant instance and open a repository inside the Home Assistant Community Store.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=Wolf2000PI&repository=ha-gluko-sync&category=integration)

[![GitHub Release](https://img.shields.io/github/v/release/Wolf2000Pi/ha-gluko-sync)](https://github.com/Wolf2000Pi/ha-gluko-sync/releases)
[![GitHub Pre-Release](https://img.shields.io/github/v/release/Wolf2000Pi/Ha-Homymiles-Battery?include_prereleases&label=pre-release)](https://github.com/Wolf2000Pi/ha-gluko-sync/releases)
[![HACS Custom](https://img.shields.io/badge/HACS-Custom-41BDF5.svg)](https://github.com/hacs/integration)
[![Downloads](https://img.shields.io/github/downloads/Wolf2000Pi/ha-gluko-sync/total)](https://github.com/Wolf2000Pi/ha-gluko-sync/releases)

## Features

- Current glucose value, trend, change (+/-) and zone (very low to very high)
- Time since last measurement, updated every 5 seconds
- Time in range today, relative GMI, averages over 30/60/90 days
- Insulin on board (IOB), carbs on board (COB) and uploader battery (optional, selectable during setup)
- Sensor start, end, and 12-hour grace period countdown
- Thresholds as diagnostic entities
- Sensor start detected from the Dexcom G7 notification log (CSV)
- Dashboard cards: see [docs/dashboard.md](docs/dashboard.md)

## Requirements

- A running Nightscout instance. Setup guide for an LXC container with MQTT: [nightscout-lxc-mqtt.md](nightscout-lxc-mqtt.md)
- Home Assistant 2025.1 or newer
- For the dashboard: [mini-graph-card](https://github.com/kalkih/mini-graph-card) (via HACS)

## Installation via HACS

1. Open HACS, then **Integrations > ⋮ > Custom repositories**.
2. Add `https://github.com/Wolf2000Pi/ha-gluko-sync` with category **Integration**.
3. Install ha-gluko-sync and restart Home Assistant.

Manual: copy `custom_components/ha_gluko_sync` into `config/custom_components/`.

## Setup

1. **Settings > Devices & services > Add integration > ha-gluko-sync**
2. Enter your Nightscout URL, e.g. `http://192.168.178.110:1337`.
3. Optional: API secret or subject token (format `name-hash`, e.g. `mqtt-reader-1234abcd`). Create the token under Nightscout **Admin Tools > Subjects** with role `readable`.
4. Select the optional Loop sensors (IOB, COB, uploader battery).
5. Optional: select the notification sensor of the Home Assistant Companion App (`sensor.<phone>_last_notification`) for sensor start detection and CSV logging.
6. Set the thresholds in mg/dL. Defaults: 54 / 70 / 180 / 250.

## Sensor start detection

The sensor start is taken from the most recent of these sources:

- Nightscout treatment of type `Sensor Change`
- Dexcom G7 notifications forwarded by the Companion App. The message "Aufwärmphase abgeschlossen" (warm-up complete) sets the start 30 minutes earlier.
- The CSV log written by the integration (option *Log Dexcom notifications to CSV*).

The Companion App must have the sensor *Last Notification* enabled under *Settings > Companion app > Manage sensors*, and `com.dexcom.g7` must be on the allow list.

Sensor lifetime: 10 days plus a 12-hour grace period.

## Notes

- The integration is read-only. It does not write data to Nightscout.
- Not a medical device. Make insulin decisions only with your approved device and your doctor's guidance.

## Development

The `hassfest` and `validate` (HACS) workflows run on every push and pull request.

## License

See [LICENSE](LICENSE).
