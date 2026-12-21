<p align="center">
  <img src="https://raw.githubusercontent.com/pentafive/pskr-ha-bridge/main/images/logo.png" alt="PSKReporter HA Bridge" width="400">
</p>

<p align="center">
  <a href="https://www.home-assistant.io/integrations/marketplace"><img src="https://img.shields.io/badge/Home%20Assistant-Marketplace-41BDF5.svg" alt="Home Assistant Marketplace"></a>
  <a href="https://github.com/pentafive/pskr-ha-bridge/releases"><img src="https://img.shields.io/github/v/release/pentafive/pskr-ha-bridge" alt="GitHub Release"></a>
  <a href="https://github.com/pentafive/pskr-ha-bridge/blob/main/LICENSE"><img src="https://img.shields.io/github/license/pentafive/pskr-ha-bridge" alt="License"></a>
  <a href="https://github.com/pentafive/pskr-ha-bridge/actions/workflows/hacs-validation.yml"><img src="https://github.com/pentafive/pskr-ha-bridge/actions/workflows/hacs-validation.yml/badge.svg" alt="HACS Validation"></a>
  <a href="https://buymeacoffee.com/pentafive"><img src="https://img.shields.io/badge/Buy%20Me%20a%20Coffee-Support-FFDD00?logo=buymeacoffee&logoColor=black" alt="Buy Me a Coffee"></a>
</p>

Monitor amateur radio digital mode propagation from [PSKReporter.info](https://pskreporter.info/) in Home Assistant. Track FT8, FT4, WSPR, and other digital modes with real-time statistics, band activity, and feed health monitoring.

> Data from [PSK Reporter](https://pskreporter.info/) by Philip Gladstone (N1DQ). Live spots from [mqtt.pskreporter.info](https://www.mqtt.pskreporter.info/) by [Tom Fanning, M0LTE](https://github.com/M0LTE). If you find the MQTT feed valuable, consider [supporting M0LTE on Ko-fi](https://ko-fi.com/m0lte).

> **Disclaimer:** This project is independently developed and is not affiliated with, endorsed by, or connected to PSKReporter.info or its maintainers.

## Features

- **Personal Callsign Monitoring** - Track spots for your specific callsign (RX, TX, or both)
- **Global Propagation Monitor** - PSKReporter-wide statistics without a callsign
- **Per-Band Activity** - Monitor propagation on 160m through 6m, including 60m
- **Feed Health Monitoring** - Real-time MQTT connection and data flow status
- **Low-Resource Mode** - Count-only option for memory-constrained devices
- **Light on the feed** - Global monitoring uses the feed's own 1% sample by default
- **Feed Service Status** - The feed operator's own status, so you can tell a fault upstream from one on your side
- **Receiver Info** - The antenna, rig and decoder PSK Reporter lists for your station
- **Band Filtering** - Focus on specific bands (e.g., 20m, 40m, 6m)
- **DXCC Wanted List** - Get alerts when specific DXCC/band combinations are spotted
- **Activity Heatmap** - 24-hour rolling hour×band spot matrix for visualization
- **Dashboard Presets** - Minimal, Standard, or Full dashboard complexity
- **Two Deployment Options** - Native Home Assistant integration or Docker/MQTT bridge

## Monitor Modes

### Personal Monitor (Callsign Required)

Track spots where you are the sender or receiver:
- See who's hearing your signal and from where
- Monitor band conditions for your location
- Track DX achievements and propagation patterns

### Global Monitor (No Callsign)

Monitor PSKReporter-wide network activity:
- View overall band conditions across the network
- Track which bands are open globally
- Monitor PSKReporter feed health
- Ideal for non-hams or general propagation awareness

## Installation

### Option 1: Home Assistant Integration (Recommended)

<!-- ha-marketplace:exclude-start -->
Install it from the Home Assistant Marketplace:

1. Open **Settings > Marketplace** (Home Assistant 2026.11 or newer; on older versions, open **HACS**)
2. Search for "PSKReporter" and install it
3. Restart Home Assistant if asked (HACS always needs a restart)

Then set it up:
<!-- ha-marketplace:exclude-end -->

1. Go to **Settings > Devices & Services > Add Integration**
2. Search for "PSKReporter Monitor" and configure

### Option 2: Docker/MQTT Bridge (standalone alternative)

For container deployment or MQTT-based integration:

1. **Clone the repository:**
    ```bash
    git clone https://github.com/pentafive/pskr-ha-bridge.git
    cd pskr-ha-bridge
    ```

2. **Configure:** Copy `.env.example` to `.env` and edit:
    ```bash
    cp .env.example .env
    nano .env
    ```

3. **Run with Docker Compose:**
    ```bash
    docker compose up -d
    ```

## Sensors

### Personal Monitor Sensors

| Category | Sensor | Description | Unit |
|----------|--------|-------------|------|
| **Activity** | Total Spots | Spots in last 15 minutes | spots |
| **Activity** | Unique Stations | Distinct callsigns | stations |
| **Activity** | Spots per Minute | Current activity rate | spots/min |
| **Activity** | Spots (1h) | Spots in last hour | spots |
| **Activity** | Last Spot Time | When last spot received | timestamp |
| **Propagation** | Most Active Band | Band with most spots | band |
| **Propagation** | Most Active Mode | Mode with most spots | mode |
| **Propagation** | Maximum Distance | Furthest spot | km |
| **Propagation** | Min Distance | Closest spot | km |
| **Propagation** | Avg Distance | Mean distance | km |
| **Propagation** | Average SNR | Mean signal-to-noise | dB |
| **Propagation** | Min SNR | Weakest signal | dB |
| **Propagation** | Max SNR | Strongest signal | dB |
| **Geographic** | Unique Countries | DXCC countries worked (with names) | countries |
| **Geographic** | Farthest Station | Callsign of farthest contact | callsign |
| **Geographic** | Dominant Direction | Compass direction with most spots | direction |
| **Derived** | DX Ratio | % of spots > 5000 km | % |
| **Derived** | Propagation Score | Composite quality metric | score |
| **Wanted** | Wanted Matches | Matches in current stats window | matches |
| **Wanted** | Wanted List Size | Configured wanted list entries | entries |
| **Per-Band** | {band} Spots | Spot count on each HF band (160m-6m) | spots |
| **Per-Band** | {band} Avg SNR | Average SNR per band | dB |
| **Per-Band** | {band} Max Distance | Farthest spot per band | km |
| **Per-Band** | {band} Stations | Unique stations per band | stations |
| **Per-Band** | {band} Countries | Unique countries per band | countries |
| **Activity** | Activity Heatmap | 24h rolling hour×band spot matrix | spots |
| **Connection** | Connection Status | MQTT connected | Connected/Disconnected |
| **Health** | Feed Status | Data flowing | Healthy/Unhealthy |
| **Health** | Message Rate | MQTT messages/min | msg/min |
| **Health** | Feed Latency | Time since last message | seconds |
| **Health** | Connection Uptime | Time connected | seconds |
| **Health** | Reconnect Count | Connection restarts | count |
| **Health** | Sequence Gaps | Missed messages detected | count |
| **Health** | Parse Errors | Malformed messages | count |
| **Service** | Service Status | The feed operator's status: working normally, one server at fault, no spots from PSK Reporter, not delivering, or not publishing. Unknown when the status cannot be read | state |
| **Service** | Service Spot Rate | Spots per second arriving at the feed from PSK Reporter | spots/s |
| **Station** | Receiver Info | Decoder PSK Reporter lists for your station; antenna, rig and grid as attributes. "Not listed" if you are not reporting | text |

**v2.8.0:** Personal mode has 87 sensors + 2 binary sensors (9 activity + 10 extended + 2 wanted + 1 heatmap + 7 health + 2 service + 1 receiver info + 55 per-band + 1 feed health binary + 1 wanted match binary).

### Global Monitor Sensors

| Category | Sensor | Description | Unit |
|----------|--------|-------------|------|
| **Activity** | Global Spots | Every message received from the feed, before any local sampling | spots |
| **Activity** | Global Unique Stations | Stations seen | stations |
| **Propagation** | Most Active Band (Global) | Top band | band |
| **Propagation** | Most Active Mode (Global) | Top mode | mode |
| **Per-Band** | 160m Activity | 160m spot count | spots |
| **Per-Band** | 80m Activity | 80m spot count | spots |
| **Per-Band** | 40m Activity | 40m spot count | spots |
| **Per-Band** | 30m Activity | 30m spot count | spots |
| **Per-Band** | 20m Activity | 20m spot count | spots |
| **Per-Band** | 17m Activity | 17m spot count | spots |
| **Per-Band** | 15m Activity | 15m spot count | spots |
| **Per-Band** | 12m Activity | 12m spot count | spots |
| **Per-Band** | 10m Activity | 10m spot count | spots |
| **Per-Band** | 6m Activity | 6m spot count | spots |
| **Activity** | Activity Heatmap | 24h rolling hour×band matrix | spots |
| **Health** | *(same as personal)* | | |
| **Service** | Service Status, Service Spot Rate | *(same as personal)* | |

### Binary Sensors

| Sensor | Description |
|--------|-------------|
| Feed Health | ON when data flowing, OFF when stale (personal: >300s, global: >60s) |
| Wanted Match | ON when a wanted DXCC/band combo was spotted in the stats window (personal only) |

## Understanding the Data

### What is PSKReporter?

[PSKReporter.info](https://pskreporter.info/) is a real-time database of amateur radio digital mode reception reports. When software like WSJT-X decodes a digital signal, it automatically reports the reception to PSKReporter, creating a global picture of radio propagation.

### Spots vs Messages

- **Spot**: A reception report (Station A heard Station B on frequency X with SNR Y)
- **Message**: Raw MQTT message from the PSKReporter feed

### Feed Health

The `feed_health` binary sensor and `feed_status` sensor indicate data flow status.

**v2.2.0+:** Activity-aware thresholds reduce false alarms for personal monitors:
- **Personal Monitor:** 300-second threshold (amateur radio spots are naturally sparse)
- **Global Monitor:** 60-second threshold (high message volume)

**Feed Status States:**
| State | Meaning |
|-------|---------|
| Healthy | Messages received within threshold |
| Low Activity | 180-300 seconds since last message (personal only) |
| Stale | No messages beyond threshold |
| Disconnected | MQTT connection lost |

**Common reasons for Stale/Disconnected:**
- Your callsign has no activity (common during off-hours or poor propagation)
- PSKReporter MQTT feed is down (rare)
- Network connectivity issue

### Global Feed and Sample Rate (Global Mode)

Global mode has two feeds, chosen in the options:

| Feed | What you receive | Global Spots counts | Per-band, mode and station figures count |
|------|------------------|------------------|------------------|
| **Sampled** (default) | A random 1% of all spots in every mode, chosen by the feed's server. About 4 to 5 messages a second | every message received: 1 spot in 100 | the same: 1 spot in 100 |
| **Full** | Every FT8 and FT4 spot, several hundred a second | every message received: every spot | 1 message in N, processed locally (Sample Rate, default 10) |

The Activity Heatmap counts every message received on one of the bands it lists (160m to 6m), on either feed.

The sampled feed is the default because the feed's [terms of use](https://www.mqtt.pskreporter.info/#terms) ask programs with many users not to take whole bands; too many clients doing that has taken the service down before. Both feeds cover every band. The sampled feed also carries modes other than FT8 and FT4, so the shares between bands and modes can differ from the Full feed's. Counts are not scaled up: the `sample_rate` attribute on Global Spots gives the rate behind the per-band, mode and station figures (`1:100` on the sampled feed).

A personal monitor is not sampled. It processes every spot for your callsign.

### Feed Service Status

The Service Status sensor shows what the feed's operator reports about the service, read from [the feed's status page](https://www.mqtt.pskreporter.info/status.html) data every 10 minutes (one request for the whole Home Assistant instance, however many monitors you have). Use it with Feed Status: if your feed is stale and Service Status shows a fault, the cause is upstream. It can be switched off in the options.

### Band Activity

Per-band sensors show relative propagation conditions:
- **High counts** = Band is open, propagation is good
- **Low/zero counts** = Band closed or inactive

### DXCC/Band Wanted List

**v2.4.0+:** Configure a list of DXCC country/band combinations you're chasing. When a matching spot appears, the integration fires a `pskr_wanted_spot` event (HACS) or publishes MQTT sensors (Docker).

**Format:** Comma-separated `DXCC_CODE:BAND` pairs. Example: `339:20m,150:40m,100:6m`

Find DXCC codes at [country-files.com](https://www.country-files.com/category/adif-country-files/).

The wanted list is a **detector, not a filter** — all spots still flow normally through your existing filters. Wanted matches trigger additional sensors and events on top of normal operation.

**Direction-aware matching:**
- **RX mode:** Checks the sender's DXCC code (who is calling you)
- **TX mode:** Checks the receiver's DXCC code (who heard you)
- **Dual mode:** Checks both directions

## Configuration

### Home Assistant Integration

The setup wizard guides you through configuration:

**Step 1: Choose Monitor Type**
| Option | Description |
|--------|-------------|
| Personal Monitor | Track spots for your callsign (requires valid amateur radio callsign) |
| Global Monitor | Network-wide propagation statistics (no callsign needed) |

**Step 2: Personal Monitor Only**
| Option | Description |
|--------|-------------|
| Callsign | Your amateur radio callsign (e.g., W1AW, KD5QLM/P) |
| Direction | RX (being heard), TX (hearing others), or Both |

**Callsign Format:** 1-3 letters/numbers, followed by a digit, then 0-4 characters ending in a letter. Optional `/` suffix allowed (e.g., W1ABC/P for portable).

#### Options (After Setup)

Configure filtering via **Settings > Devices & Services > PSKReporter > Configure**.

**Both Modes:**
| Option | Description | Default |
|--------|-------------|---------|
| Connection Transport | MQTT transport method (see Transport Options below) | WebSocket+TLS |
| Count-Only Mode | Don't store individual spots (reduces memory) | Off |
| Check Feed Service Status | Read the feed operator's status every 10 minutes | On |

**Global Mode Only:**
| Option | Description | Default |
|--------|-------------|---------|
| Global Feed | Sampled (1% of all spots, all modes) or Full (every FT8 and FT4 spot) | Sampled |
| Sample Rate | Full feed only: process 1 in N messages (range: 1-100, where 1 = all) | 10 |

**Personal Mode Only:**
| Option | Description | Default |
|--------|-------------|---------|
| Minimum Distance | Filter spots closer than X km | 0 (disabled) |
| Maximum Distance | Filter spots farther than X km | 0 (disabled) |
| Mode Filter | Only show specific digital modes (FT8, FT4, etc.) | All |
| Callsign Allow List | Only include spots involving these callsigns (comma-separated) | Empty |
| Callsign Block List | Exclude spots involving these callsigns (comma-separated) | Empty |
| Country Allow List | Only include spots from these DXCC codes (comma-separated) | Empty |
| Country Block List | Exclude spots from these DXCC codes (comma-separated) | Empty |
| Band Filter | Only include spots on these bands (multi-select) | All |
| DXCC/Band Wanted List | DXCC:Band pairs to watch for — fires events on match (e.g., `339:20m,150:40m`) | Empty |

### Docker Bridge

All configuration via environment variables. See `.env.example` for the full list.

| Variable | Description | Default |
|----------|-------------|---------|
| `MY_CALLSIGN` | Your callsign | *required* |
| `HA_MQTT_BROKER` | MQTT broker host | `homeassistant.local` |
| `HA_MQTT_PASS` | MQTT password | `""` |
| `SCRIPT_DIRECTION` | `rx`, `tx`, or `dual` | `rx` |
| `SPOT_BAND_FILTER` | Only include these bands (comma-separated, e.g., `20m,40m,6m`) | `""` (all) |
| `DXCC_WANTED` | DXCC:Band pairs to watch for (e.g., `339:20m,150:40m`) | `""` |

## Requirements

- **Home Assistant** 2024.12 or newer (for the integration)
- **Internet connection** for PSKReporter MQTT feed
- **Optional**: Amateur radio callsign (for personal monitoring)

### For Docker Bridge Only
- **MQTT Broker** - Mosquitto or compatible
- **MQTT Integration** - Home Assistant MQTT with discovery enabled

## Technical Details

### Data Source

This integration connects to the public PSKReporter MQTT feed at `mqtt.pskreporter.info`.

### Transport Options

**v2.2.0+:** Configurable transport modes for different network environments.

| Transport | Port | Protocol | Recommended |
|-----------|------|----------|-------------|
| WebSocket + TLS | 1886 | WSS | ✅ Default, most firewall-friendly |
| TCP + TLS | 1884 | MQTTS | Good alternative |
| WebSocket | 1885 | WS | If TLS issues |
| TCP plain | 1883 | MQTT | Not recommended (unencrypted) |

The `connection_status` sensor shows the active transport mode and port in its attributes.

### Topic Structure

Personal monitor subscribes to callsign-specific topics:
```
pskr/filter/v2/+/+/{callsign}/+/#  (RX - spots received by callsign)
pskr/filter/v2/+/+/+/{callsign}/#  (TX - spots sent by callsign)
```

A personal monitor also subscribes to `pskr/rxinfo/{callsign}`, one retained message with your station's receiver details.

Global monitor subscribes to the feed's 1% sample (default):
```
pskr/filter/v2raw_1pc/#
```
or, with the Full feed chosen, to FT8/FT4 (90%+ of traffic):
```
pskr/filter/v2/+/FT8/+/+/#
pskr/filter/v2/+/FT4/+/+/#
```

### Resource Usage

| Mode | MQTT Messages/min | Memory | CPU Impact |
|------|-------------------|--------|------------|
| Personal | 10-100 | ~50KB | Minimal |
| Global (1:10) | ~150 processed | ~1KB | Minimal |
| Global (1:1) | ~1500 | ~5KB | Low |

## Documentation

- **[Dashboard Generator](https://pentafive.github.io/pskr-ha-bridge/dashboard-generator.html)** - Generate a customized dashboard for your callsign
- [Dashboard Examples](https://github.com/pentafive/pskr-ha-bridge/wiki/Dashboard-Examples) - Lovelace configurations
- [Troubleshooting](https://github.com/pentafive/pskr-ha-bridge/wiki/Troubleshooting) - Common issues
- [PSKReporter Data](https://github.com/pentafive/pskr-ha-bridge/wiki/PSKReporter-Data) - Understanding the feed
- [Roadmap](docs/ROADMAP.md) - Planned features

## Contributing

Contributions welcome! See [CONTRIBUTING.md](CONTRIBUTING.md) for guidelines.

## Security

Report security vulnerabilities privately. See [SECURITY.md](SECURITY.md).

## Support

If you find this integration useful:
- [Buy Me a Coffee](https://buymeacoffee.com/pentafive) — Support development of this and other HA integrations
- [Support M0LTE on Ko-fi](https://ko-fi.com/m0lte) — Tom provides the PSKReporter MQTT feed that makes this integration possible

## Disclaimer

This project is independently developed and is not affiliated with, endorsed by, or connected to [PSKReporter.info](https://pskreporter.info/) or its maintainers. All spot data is provided by the PSKReporter MQTT feed and remains the property of PSKReporter.

## License

MIT License - see [LICENSE](LICENSE) for details.

## Resources

- [PSKReporter.info](https://pskreporter.info/) - Official PSKReporter website
- [PSKReporter MQTT Documentation](http://mqtt.pskreporter.info/) - MQTT feed details
- [WSJT-X](https://wsjt.sourceforge.io/) - FT8/FT4 software
- [Home Assistant MQTT Integration](https://www.home-assistant.io/integrations/mqtt/)
