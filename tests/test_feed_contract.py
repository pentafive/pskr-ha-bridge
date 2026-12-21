"""What the integration sends to and reads from mqtt.pskreporter.info.

The rules come from the feed's own documentation:
https://www.mqtt.pskreporter.info/
"""
from __future__ import annotations

import time
from unittest.mock import MagicMock

import pytest
from homeassistant.core import HomeAssistant
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.pskr.config_flow import validate_callsign
from custom_components.pskr.const import (
    ATTRIBUTION,
    CONF_CALLSIGN,
    CONF_DIRECTION,
    DIRECTION_DUAL,
    DIRECTION_RX,
    DIRECTION_TX,
    DOMAIN,
)
from custom_components.pskr.coordinator import (
    PSKReporterCoordinator,
    SpotData,
    spot_time,
    topic_callsign,
)


@pytest.mark.parametrize(
    ("callsign", "in_topic"),
    [
        ("W1ABC", "W1ABC"),
        ("w1abc/p", "W1ABC.P"),
        ("F/M0LTE/P", "F.M0LTE.P"),
    ],
)
def test_slash_in_a_callsign_is_a_dot_in_the_topic(callsign: str, in_topic: str) -> None:
    assert topic_callsign(callsign) == in_topic


async def test_portable_callsign_subscribes_to_one_topic_level(
    hass: HomeAssistant, enable_integration: None
) -> None:
    entry = MockConfigEntry(
        domain=DOMAIN, data={CONF_CALLSIGN: "W1ABC/P", CONF_DIRECTION: DIRECTION_DUAL}
    )
    entry.add_to_hass(hass)
    coordinator = PSKReporterCoordinator(hass, entry)
    coordinator._mqtt_client = MagicMock()

    coordinator._subscribe_topics()

    topics = [call.args[0] for call in coordinator._mqtt_client.subscribe.call_args_list]
    assert topics == [
        "pskr/filter/v2/+/+/+/W1ABC.P/#",
        "pskr/filter/v2/+/+/W1ABC.P/+/#",
        "pskr/rxinfo/W1ABC.P",
    ]
    # the spot itself keeps the slash, so matching still uses the callsign as entered
    assert coordinator.callsign == "W1ABC/P"


@pytest.mark.parametrize(
    "callsign", ["W1ABC", "W1ABC/P", "F/M0LTE", "F/M0LTE/P", "VP2E/W1ABC", "W1ABC/QRP", "9A1A"]
)
def test_callsigns_accepted(callsign: str) -> None:
    assert validate_callsign(callsign) is None


@pytest.mark.parametrize("callsign", ["", "W1ABC+", "W1ABC/#", "W1 ABC", "/W1ABC", "W1ABC/"])
def test_callsigns_refused(callsign: str) -> None:
    assert validate_callsign(callsign) is not None


def test_transmission_start_is_preferred_over_the_reported_time() -> None:
    assert spot_time({"t": 1795388487, "t_tx": 1795388475}) == 1795388475


def test_reported_time_is_used_when_the_start_is_not_known() -> None:
    assert spot_time({"t": 1795388487}) == 1795388487


def test_parsed_spot_carries_the_transmission_start(
    hass: HomeAssistant, enable_integration: None
) -> None:
    entry = MockConfigEntry(domain=DOMAIN, data={CONF_CALLSIGN: "W1ABC"})
    entry.add_to_hass(hass)
    coordinator = PSKReporterCoordinator(hass, entry)
    spot = coordinator._parse_spot(
        {"sq": 1, "f": 14075528, "md": "FT8", "rp": 4, "t": 1795388487, "t_tx": 1795388475,
         "sc": "PP2CS", "sl": "GH53nw76", "rc": "W1ABC", "rl": "EN41WT", "sa": 108, "ra": 291,
         "b": "20m"},
        "pskr/filter/v2/20m/FT8/PP2CS/W1ABC/GH53/EN41/108/291",
    )
    assert spot.timestamp == 1795388475
    assert spot.band == "20m"


def test_credit_names_both_people_the_terms_ask_for() -> None:
    assert "Philip Gladstone" in ATTRIBUTION
    assert "Tom Fanning M0LTE" in ATTRIBUTION


def test_local_clock_is_the_last_resort_for_spot_time() -> None:
    before = time.time()
    assert before <= spot_time({}) <= time.time()
    assert before <= spot_time({"t": True, "t_tx": "soon"}) <= time.time()


def _spot(sender: str, receiver: str, sender_dxcc: str, receiver_dxcc: str, km: float) -> SpotData:
    return SpotData(
        sender_callsign=sender, receiver_callsign=receiver, frequency=14.074, mode="FT8",
        snr=-5, timestamp=time.time(), sender_locator="FN42", receiver_locator="JO01",
        distance_km=km, sender_dxcc=sender_dxcc, receiver_dxcc=receiver_dxcc, band="20m",
    )


@pytest.mark.parametrize("callsign", ["W1ABC", "W1ABC/P"])
async def test_dual_mode_never_counts_this_station_as_the_far_end(
    hass: HomeAssistant, enable_integration: None, callsign: str
) -> None:
    entry = MockConfigEntry(
        domain=DOMAIN, data={CONF_CALLSIGN: callsign, CONF_DIRECTION: DIRECTION_DUAL}
    )
    entry.add_to_hass(hass)
    coordinator = PSKReporterCoordinator(hass, entry)
    heard_me = _spot(callsign, "G4XYZ", "291", "223", 5200.0)   # I sent, England heard
    i_heard = _spot("JA1ZZZ", callsign, "339", "291", 900.0)    # Japan sent, I heard

    assert coordinator._other_station(heard_me) == ("G4XYZ", "223")
    assert coordinator._other_station(i_heard) == ("JA1ZZZ", "339")

    coordinator._spots = [heard_me, i_heard]
    data = await coordinator._async_update_data()

    assert data.unique_stations == 2
    assert data.farthest_station == "G4XYZ"
    assert data.band_stats["20m"].unique_stations == 2
    assert data.unique_countries == 2


@pytest.mark.parametrize(
    ("direction", "far_end"), [(DIRECTION_RX, "PP2CS"), (DIRECTION_TX, "N9EAT")]
)
def test_single_direction_modes_keep_their_fixed_far_end(
    hass: HomeAssistant, enable_integration: None, direction: str, far_end: str
) -> None:
    entry = MockConfigEntry(domain=DOMAIN, data={CONF_CALLSIGN: "W1ABC", CONF_DIRECTION: direction})
    entry.add_to_hass(hass)
    coordinator = PSKReporterCoordinator(hass, entry)
    assert coordinator._other_station(_spot("PP2CS", "N9EAT", "108", "291", 100.0))[0] == far_end


def test_per_band_unique_id_is_exactly_as_released() -> None:
    coordinator = MagicMock()
    coordinator.callsign = "W1ABC"
    coordinator.direction = "rx"
    from custom_components.pskr import sensor as sensor_module

    sensor = sensor_module.PSKReporterPersonalBandSensor(coordinator, "20m", "spots")
    assert sensor.unique_id == "W1ABC_rx_band_20m_spots"
