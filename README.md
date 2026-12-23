# Netze BW Portal Integration for Home Assistant

<p align="center">
  <img src="https://raw.githubusercontent.com/cygnusb/ha-netze-bw/main/assets/logo.svg" width="220" alt="Netze BW Portal logo">
</p>

[![GitHub Release][release-badge]][release-url]
[![GitHub Downloads (all assets, all releases)][downloads-badge]][release-url]
[![Marketplace / HACS Default][hacs-badge]][hacs-url]
[![HA Version][ha-badge]][ha-url]
[![License][license-badge]][license-url]
[![GitHub commit activity][commits-badge]][commits-url]
[![Validate][validate-badge]][validate-url]
[![GitHub Stars][stars-badge]][stars-url]

Home Assistant integration for the [Netze BW portal](https://meine.netze-bw.de) — automatic smart meter discovery, real-time sensors, and up to 30 days of energy history for the Energy Dashboard.

Project website (German): **[cygnusb.github.io/ha-netze-bw](https://cygnusb.github.io/ha-netze-bw/)**

## Features

- Authenticates via username/password against the Netze BW Auth0 login
- Auto-discovers all active IMS (intelligent metering system) meters
- Polls every **6 hours** for fresh data
- Backfills up to **30 days** of daily and hourly consumption history into the HA Energy Dashboard (Long-Term Statistics)
- Incremental history updates — only missing days are re-fetched, not the full window every cycle
- Supports both consumption and feed-in (Einspeisung) meters
- Bidirectional meters (Zweirichtungszähler) get **two separate devices** — one for grid consumption (Bezug) and one for feed-in — even when the portal reports them as a single installation

> **Upgrading to 0.6.0 from an earlier version?** Entity and statistic IDs changed:
> every meter is now keyed by installation **and direction**, which fixes
> bidirectional meters previously only reporting feed-in
> ([#3](https://github.com/cygnusb/ha-netze-bw/issues/3)). After the update,
> remove the orphaned old entities/devices and re-select the new statistics in
> the Energy Dashboard. History is re-imported automatically from the portal for
> the configured backfill window.

## Sensors

Each discovered meter gets the following sensors:

### Energy sensors

| Sensor | Description | Unit | State class |
|---|---|---|---|
| Daily energy | Last reported daily consumption or feed-in from the portal API | kWh | — |
| Daily consumption | Latest daily value from the backfilled history | kWh | Measurement |
| Hourly consumption | Latest hourly value from the backfilled history | kWh | Measurement |
| 15-minute consumption | Latest 15-minute value from the backfilled history (if enabled) | kWh | Measurement |
| Total reading | Current cumulative meter reading | kWh | Total increasing |
| 7 day sum | Sum of the last 7 days | kWh | — |
| 30 day sum | Sum of the last 30 days | kWh | — |
| Last measurement date | Timestamp of the last measurement point | — | — |

### Diagnostic sensors

| Sensor | Description |
|---|---|
| Serial number | Meter serial number |
| Metering code | MeLo-ID (formatted in groups of 4) |
| SMGW ID | Smart meter gateway ID |
| Value types | Available measurement value types |
| Statistic IDs | Recorder statistic IDs for this meter (state: hourly; attributes: daily/hourly/15min) — copy these into dashboard cards |
| History status | `ok` / `gaps` / `error` / `disabled` |
| Last daily history point | Timestamp of the newest daily statistic pushed to HA |
| Last hourly history point | Timestamp of the newest hourly statistic pushed to HA |
| Last 15-minute history point | Timestamp of the newest 15-minute statistic pushed to HA |
| Last history backfill | Timestamp of the last successful history fetch |
| Open history gaps | Number of date gaps still missing from the expected window |
| Last data fetch | Timestamp of the last coordinator update |
| Next data fetch | Scheduled time of the next coordinator update |

## Energy Dashboard

Daily and hourly history data is exported as **Long-Term Statistics** under the IDs:

```
netze_bw_portal:<meter_id>_daily
netze_bw_portal:<meter_id>_hourly
```

Add these as an **Electricity grid** or **Solar panels** source in **Settings → Energy** to see up to 30 days of consumption or feed-in history.

On first setup, the integration fetches all 30 days of daily history (one API call) and all 30 days of hourly history (one call per day with a short delay). Subsequent polls only re-fetch the last 2 days (recheck window, because data arrives with a delay) plus any gaps.

## Plotly Graph Example

A ready-to-use [Plotly Graph Card](https://github.com/dbuezas/lovelace-plotly-graph-card) example is included in [`examples/plotly_netze_bw.yaml`](examples/plotly_netze_bw.yaml). It shows the grid balance per hour:

- consumption as bars pointing up, feed-in pointing down, in average kW per hour (an hourly value in kWh is numerically the average power in kW); the tooltip shows both kWh and kW
- daily totals in kWh above every day that is fully loaded
- buttons to switch between 24 hours, 3 days and 7 days (the card loads the extra days itself)
- hatched areas for missing hours and a dotted area from the last available hour up to now, both computed from the loaded statistics
- night-time shading from the `sun.sun` integration

![Plotly graph showing hourly consumption up and feed-in down, daily totals, night shading and the period without data yet](examples/plotly.png)

Replace the two placeholders in the `entity:` lines under `entities:` with **statistic IDs** (`netze_bw_portal:..._hourly`), **not** `sensor.*` entity IDs. The easiest way (v0.6.2+): open the meter's device page and copy the value of the diagnostic sensor **"Statistic IDs" / „Statistik-IDs"** — its state is the hourly statistic ID, and the daily/15-minute variants are in its attributes. Alternatively, find them in **Developer Tools → Statistics** by filtering for `netze_bw_portal`. (They are built from the internal installation ID plus the direction, so you cannot derive them from the entity names.)

Home Assistant stores the imported history as hourly statistics only, including the 15-minute series, so the card cannot show 15-minute bars.

## Installation

### Marketplace / HACS (recommended)

[![Open your Home Assistant instance and open this repository in the Marketplace.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=cygnusb&repository=ha-netze-bw&category=integration)

Netze BW Portal is in the default catalog, so you do not need to add a custom repository. The button above works with both the Marketplace and HACS.

**Home Assistant 2026.11 and newer** (the Marketplace is built in):

1. Go to **Settings** > **Marketplace**
2. Search for **Netze BW Portal** and click **Install**
3. Restart Home Assistant

**Home Assistant 2025.1 to 2026.10** (HACS):

1. Open **HACS** in the sidebar
2. Search for **Netze BW Portal** and click **Download**
3. Restart Home Assistant

### Manual

1. Copy the `custom_components/netze_bw_portal` folder into your Home Assistant `config/custom_components/` directory
2. Restart Home Assistant

## Configuration

1. Go to **Settings** > **Devices & Services**
2. Click **Add Integration** and search for **Netze BW Portal**
3. Enter your meine.netze-bw.de email and password
4. Select which meters to monitor and configure history options
5. The integration creates sensors automatically

### Setup options

Configured during initial setup (and adjustable later via **Configure**):

| Option | Default | Description |
|---|---|---|
| Enabled meters | all | Select which meters to track |
| Enable daily history backfill | on | Push daily statistics to the Energy Dashboard |
| Enable hourly history backfill | on | Push hourly statistics to the Energy Dashboard |
| Enable 15-minute history backfill | off | Push 15-minute statistics to the Energy Dashboard |
| History backfill days | 30 | How many days of history to maintain (1–30) |

All options can be changed at any time by clicking **Configure** on the integration card.

## Multiple Portal Accounts

If consumption and feed-in of your meter are registered under two different `meine.netze-bw.de` accounts, add the integration once per account: **Settings → Devices & Services → Netze BW Portal → Add service**. Each account keeps its own login and options.

If one account reports both directions of the same installation, deselect that installation in the other account. Otherwise both accounts write to the same devices and statistics.

## Debug Logging

```yaml
logger:
  logs:
    custom_components.netze_bw_portal: debug
```

## Known Limitations

- Accounts with MFA (multi-factor authentication) or additional interactive login steps are not supported
- Portal data for a given day is typically available with a delay of **1–2 days** — the integration automatically re-checks the last 2 days on every poll cycle to pick up late-arriving data
- Hourly history from the portal is available approximately 6 hours after the end of each hour
- The initial full 30-day hourly backfill makes one API request per day (30 requests total) with a 0.3 s delay between them; this runs once on first setup and after a storage schema migration

## Requirements

- Home Assistant 2025.1.0 or newer
- A registered account at [meine.netze-bw.de](https://meine.netze-bw.de)
- At least one active IMS meter linked to your account

## License

This project is licensed under the MIT License. See [LICENSE](LICENSE) for details.

[release-badge]: https://img.shields.io/github/v/release/cygnusb/ha-netze-bw?include_prereleases
[release-url]: https://github.com/cygnusb/ha-netze-bw/releases
[downloads-badge]: https://img.shields.io/github/downloads/cygnusb/ha-netze-bw/total
[hacs-badge]: https://img.shields.io/badge/Marketplace%20%2F%20HACS-Default-41BDF5.svg
[hacs-url]: https://www.hacs.xyz/docs/marketplace/
[ha-badge]: https://img.shields.io/badge/HA-2025.1.0+-blue.svg
[ha-url]: https://www.home-assistant.io/
[license-badge]: https://img.shields.io/badge/license-MIT-green.svg
[license-url]: https://github.com/cygnusb/ha-netze-bw/blob/main/LICENSE
[commits-badge]: https://img.shields.io/github/commit-activity/y/cygnusb/ha-netze-bw
[commits-url]: https://github.com/cygnusb/ha-netze-bw/commits/main
[validate-badge]: https://img.shields.io/github/actions/workflow/status/cygnusb/ha-netze-bw/validate.yml?label=validate&logo=github
[validate-url]: https://github.com/cygnusb/ha-netze-bw/actions/workflows/validate.yml
[stars-badge]: https://img.shields.io/github/stars/cygnusb/ha-netze-bw?style=flat
[stars-url]: https://github.com/cygnusb/ha-netze-bw/stargazers
