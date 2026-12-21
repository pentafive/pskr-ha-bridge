# PSKReporter Data

## What is PSKReporter?

[PSKReporter.info](https://pskreporter.info/) is a real-time database of amateur radio digital mode reception reports. Created and maintained by Philip Gladstone (N1DQ), it aggregates reception reports from thousands of amateur radio operators worldwide.

## How It Works

```
┌─────────────┐     ┌──────────────┐     ┌─────────────────┐
│   WSJT-X    │────▶│  PSKReporter │────▶│   MQTT Feed     │
│   JS8Call   │     │   Server     │     │ mqtt.pskreporter│
│   etc.      │     └──────────────┘     └────────┬────────┘
└─────────────┘                                   │
                                                  ▼
                                         ┌────────────────┐
                                         │ Home Assistant │
                                         │  (This Bridge) │
                                         └────────────────┘
```

1. **Decoding Software** (WSJT-X, JS8Call, etc.) decodes digital signals
2. **Automatic Reporting** - Software sends reception reports to PSKReporter
3. **MQTT Feed** - PSKReporter publishes spots in real-time via MQTT
4. **This Integration** - Subscribes to MQTT and creates HA sensors

## MQTT Feed Details

### Connection

| Parameter | Value |
|-----------|-------|
| Host | mqtt.pskreporter.info |
| Authentication | None required |
| QoS | 0 (at most once) |

### Transport Options (v2.2.0+)

| Transport | Port | Protocol | Notes |
|-----------|------|----------|-------|
| WebSocket + TLS | 1886 | WSS | Default, most firewall-friendly |
| TCP + TLS | 1884 | MQTTS | Good alternative |
| WebSocket | 1885 | WS | If TLS issues |
| TCP plain | 1883 | MQTT | Not recommended (unencrypted) |

Configure transport in: Settings > Devices & Services > PSKReporter > Configure

### Topic Structure

```
pskr/filter/v2/{band}/{mode}/{sender}/{receiver}/{flow}/{sequence}
```

| Component | Description | Example |
|-----------|-------------|---------|
| band | Frequency band | 20m, 40m, etc. |
| mode | Digital mode | FT8, FT4, WSPR |
| sender | Transmitting callsign | W1ABC |
| receiver | Receiving callsign | VK2XYZ |
| flow | Message flow | rx, tx |
| sequence | Sequence number | 12345 |

### Message Payload (JSON)

```json
{
  "sq": 12345,           // Sequence number
  "f": 14074000,         // Frequency in Hz
  "md": "FT8",           // Mode
  "rp": -12,             // Signal report (dB)
  "t": 1704067200,       // Time the receiver reported (Unix seconds)
  "t_tx": 1704067200,    // When the transmission started; left out when not known
  "sc": "W1ABC",         // Sender callsign
  "rc": "VK2XYZ",        // Receiver callsign
  "sl": "FM18",          // Sender grid square
  "rl": "QF56",          // Receiver grid square
  "sa": "291",           // Sender DXCC entity code
  "ra": "150",           // Receiver DXCC entity code
  "b": "20m"             // Band
}
```

## Data Fields Explained

### Core Fields

| Field | Name | Description |
|-------|------|-------------|
| `sc` | Sender Callsign | Station that transmitted the signal |
| `rc` | Receiver Callsign | Station that received/decoded the signal |
| `f` | Frequency | Frequency in Hz (e.g., 14074000 = 14.074 MHz) |
| `md` | Mode | Digital mode (FT8, FT4, WSPR, JS8, etc.) |
| `rp` | Report | Signal-to-noise ratio in dB |
| `t` | Timestamp | Unix epoch time of reception |

### Location Fields

| Field | Name | Description |
|-------|------|-------------|
| `sl` | Sender Locator | Maidenhead grid square (4 or 6 char) |
| `rl` | Receiver Locator | Maidenhead grid square (4 or 6 char) |
| `sa` | Sender DXCC | DXCC entity code (e.g., 291=USA, 150=Australia) |
| `ra` | Receiver DXCC | DXCC entity code (e.g., 291=USA, 150=Australia) |

### Metadata

| Field | Name | Description |
|-------|------|-------------|
| `sq` | Sequence | Message sequence number (for gap detection) |
| `b` | Band | Amateur band designation (20m, 40m, etc.) |
| `t` | Reported time | Whatever the receiving software reported: the transmission start for some programs, the decode time (11 to 14 seconds later for FT8) for others |
| `t_tx` | Transmission start | Worked out by the feed where it can be. The integration uses it when present and `t` otherwise (v2.7.0+) |

### Callsigns with a slash

A `/` separates topic levels, so the feed writes it as `.` in the topic: spots for `W1ABC/P` are published under `W1ABC.P`. Enter your callsign with the slash; the integration converts it for the subscription (v2.7.0+). In entity IDs Home Assistant writes the slash as `_`, so `W1ABC/P` gives `sensor.pskreporter_w1abc_p_total_spots`; the dashboard generators do the same.

### Receiver info

`pskr/rxinfo/{callsign}` holds one retained message per active receiver, with the antenna, rig, decoder software and locator the station reports to PSK Reporter. A personal monitor subscribes to its own and shows it as the Receiver Info sensor (v2.8.0+). The feed refreshes the list hourly; an empty message means the station is no longer listed, and the sensor then reads "Not listed".

### Feed terms and status

The feed is a free volunteer service with [terms of use](https://www.mqtt.pskreporter.info/#terms) and a [service status page](https://www.mqtt.pskreporter.info/status.html). The integration follows the terms: one connection filtered to your callsign in personal mode, the 1% sample feed by default in global mode, a client ID that names the program, and reconnects that back off to two minutes. The Service Status sensor reads the status page's data file every 10 minutes (v2.8.0+).

## Understanding the Statistics

### Spots vs Messages

- **Spot**: A complete reception report (sender heard by receiver)
- **Message**: Raw MQTT message from the feed

In personal mode, each message = one spot for your callsign.
In global mode the default is the feed's own 1% sample of all spots, and every message received is counted. With the Full feed you receive every FT8 and FT4 spot: Global Spots counts them all (the heatmap counts those on the bands it lists), while the per-band, mode and station figures come from 1 message in N.

### Band Activity

Per-band sensors show how many spots occurred on each band. Higher counts indicate:
- Better propagation on that band
- More operators active on that band
- Time of day effects (different bands open at different times)

### Typical Patterns

| Time (UTC) | Active Bands |
|------------|--------------|
| 00:00-06:00 | 40m, 80m, 160m (night) |
| 06:00-12:00 | 20m, 17m, 15m (sunrise) |
| 12:00-18:00 | 20m, 15m, 12m, 10m (day) |
| 18:00-24:00 | 20m, 40m (sunset) |

### Rate Limiting (Global Mode)

Global mode processes 1 in N messages (default: 1:10) because:
- PSKReporter sees ~1500+ spots/minute globally
- Processing all would be resource-intensive
- Sampling still provides statistically valid data

At 1:10 sampling:
- 1500 spots/min → 150 processed
- Still representative of band activity
- Minimal CPU/memory impact

## Message Volume Expectations

### Personal Monitor

| Activity Level | Messages/min |
|----------------|--------------|
| Inactive | 0 |
| Light activity | 1-10 |
| Active contest | 50-200 |
| Rare DX | 100+ |

### Global Monitor

| Time Period | Messages/min |
|-------------|--------------|
| Quiet (night) | 500-1000 |
| Normal | 1000-1500 |
| Contest weekend | 2000-3000 |

## Data Accuracy

### Limitations

1. **Propagation only** - Shows who decoded you, not who heard you
2. **Software dependent** - Only stations running reporting software
3. **Internet dependent** - Requires uploading to PSKReporter
4. **Timing variation** - Reports batched by some software

### Reliability

- **High accuracy** - Data comes directly from decoding software
- **Real-time** - Typically < 30 second delay from decode to MQTT
- **Comprehensive** - Thousands of stations reporting globally

## Related Resources

- [PSKReporter.info](https://pskreporter.info/) - Official website
- [PSKReporter MQTT](https://mqtt.pskreporter.info/) - MQTT feed documentation
- [Maidenhead Locator](https://en.wikipedia.org/wiki/Maidenhead_Locator_System) - Grid square system
- [WSJT-X](https://wsjt.sourceforge.io/) - FT8/FT4 software
- [JS8Call](http://js8call.com/) - JS8 software
