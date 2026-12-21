# PSKReporter HA Bridge

Welcome to the PSKReporter HA Bridge wiki!

## Quick Links

- [Dashboard Examples](Dashboard-Examples) - Lovelace card configurations
- [Troubleshooting](Troubleshooting) - Common issues and solutions
- [PSKReporter Data](PSKReporter-Data) - Understanding the MQTT feed

## Getting Started

### Installation

1. **Home Assistant integration (Recommended)**
   - Open Settings > Marketplace (HACS on Home Assistant older than 2026.11) and search for "PSKReporter"
   - Install it
   - Restart Home Assistant if asked (HACS always needs a restart)
   - Add via Settings > Devices & Services
   - Requires Home Assistant 2024.12 or newer

2. **Docker**
   ```bash
   git clone https://github.com/pentafive/pskr-ha-bridge.git
   cp .env.example .env
   docker compose up -d
   ```

### Monitor Modes

The setup wizard asks you to choose a monitor type first:

| Mode | Callsign | Use Case |
|------|----------|----------|
| Personal | Required | Track your spots (RX, TX, or both) |
| Global | Not needed | Monitor PSKReporter-wide activity |

**Personal Mode** then asks for your callsign and direction (RX/TX/Both).
**Global Mode** skips straight to completion - no callsign needed.

## Sensors Overview

### Personal Monitor (87 sensors + 2 binary sensors in v2.8.0)
- **Activity:** Total Spots, Unique Stations, Spots/min, Spots (1h), Last Spot, Activity Heatmap
- **Propagation:** Most Active Band/Mode, Min/Avg/Max Distance, Min/Avg/Max SNR, Dominant Direction
- **Geographic:** Unique Countries, Farthest Station
- **Derived:** DX Ratio (% > 5000km), Propagation Score
- **Wanted:** Wanted Matches, Wanted List Size (+ Wanted Match binary sensor)
- **Per-Band (55 sensors):** For each of 11 bands (160m-6m, including 60m): Spots, Avg SNR, Max Distance, Stations, Countries
- **Health:** Connection Status, Feed Status, Message Rate, Latency, Uptime
- **Service:** Service Status, Service Spot Rate (the feed operator's own status)
- **Station:** Receiver Info (what PSK Reporter lists for your station)

### Global Monitor (26 sensors)
- Activity: Global Spots, Global Unique Stations, Activity Heatmap
- Propagation: Most Active Band/Mode (Global)
- Per-Band: 160m through 6m activity counts
- Health and Service: Same as personal

## What's New

### v2.8.0 Features

- **Personal monitors see every spot** - Until v2.7.0 the sample rate (default 1 in 10) was applied to personal monitors as well as global ones. Your totals, station counts and wanted-list matches now come from all of your spots, so expect them to rise.
- **Global mode uses the feed's 1% sample** - Lighter for you and for the volunteer-run feed, and it now covers every mode. The Full feed is still available in the options.
- **Service Status** - Two sensors with the feed operator's own status and the spot rate arriving from PSK Reporter.
- **Receiver Info** - The decoder, antenna, rig and grid PSK Reporter lists for your station.

### v2.7.0 Features

- **60m band** - Per-band sensors, the band filter and the activity heatmap now include 60m (5 MHz).

### v2.6.0 Features

- **Activity Heatmap** - Rolling 24-hour activity matrix (hour x band) as sensor attribute for visualization. New `activity_heatmap` sensor for both personal and global monitors.
- **Dashboard Generator Presets** - `--preset minimal|standard|full` for different complexity levels. Minimal uses native HA cards only (no HACS frontend dependencies).
- **Disconnect Rate-Limiting (v2)** - Max 1 WARNING per 5 minutes during extended MQTT outages, with disconnect count summary. Replaces v2.5.0 approach that still produced excessive warnings.

### v2.5.0 Features

- **DXCC Name Mapping** - Country names now appear alongside ADIF numeric codes in sensor attributes
- **Bearing/Direction Sensor** - New `dominant_direction` sensor showing compass direction with most spots, plus `bearing_degrees` attribute
- **Farthest Station Enrichment** - Now includes `bearing_degrees` and `country` attributes
- **Better Disconnect Reasons** - Human-readable MQTT disconnect reason messages with paho-mqtt reason code mapping
- **BMC Support Badge** - Buy Me a Coffee badge and support section

### v2.4.0 Features

- **Band Filter** - Focus on specific bands (e.g., 20m, 40m, 6m) via multi-select (HACS) or `SPOT_BAND_FILTER` env var (Docker)
- **DXCC/Band Wanted List** - Configure DXCC:Band pairs to watch for (e.g., `339:20m,150:40m`). Fires `pskr_wanted_spot` events on match (HACS) or publishes MQTT sensors (Docker). Direction-aware: RX checks sender DXCC, TX checks receiver, Dual checks both.
- **Wanted Match Sensors** - `wanted_match` binary sensor (ON when matched), `wanted_match_count` sensor, `wanted_list_size` sensor (personal mode only)

### v2.3.0 Features

- **Rich Per-Band Statistics** - 50 new sensors for HF bands (10 bands × 5 metrics each)
- **Extended Aggregate Sensors** - Min/avg distance, min/max SNR, unique countries, farthest station
- **Derived Metrics** - DX ratio and propagation score for at-a-glance conditions
- **Geographic Tracking** - Track DXCC countries worked with detailed lists in attributes

### v2.2.0 Features

- **Activity-Aware Health Thresholds** - Personal monitors use 5-minute threshold (vs 1-minute for global) to reduce false alarms during normal low-activity periods
- **Granular Feed Status** - States: Healthy, Low Activity, Stale, Disconnected
- **Configurable Transport** - Choose between WebSocket+TLS (default), TCP+TLS, WebSocket, or TCP via integration options

## Support

- [GitHub Issues](https://github.com/pentafive/pskr-ha-bridge/issues)
- [PSKReporter.info](https://pskreporter.info/)
