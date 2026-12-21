"""Band coverage, tested through the integration's own code."""
from __future__ import annotations

from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.pskr import sensor as sensor_module
from custom_components.pskr.const import (
    BAND_MAPPING,
    CONF_CALLSIGN,
    DOMAIN,
    HF_BANDS,
    MONITOR_GLOBAL,
)
from custom_components.pskr.coordinator import BandStats, PSKReporterCoordinator


def test_band_list_covers_160m_to_6m_including_60m() -> None:
    assert HF_BANDS == [
        "160m", "80m", "60m", "40m", "30m", "20m", "17m", "15m", "12m", "10m", "6m",
    ]


def test_every_listed_band_has_a_frequency_range() -> None:
    for band in HF_BANDS:
        low, high = BAND_MAPPING[band]
        assert low < high


@pytest.mark.parametrize(
    ("freq_mhz", "band"),
    [(5.3572, "60m"), (5.3665, "60m"), (3.573, "80m"), (7.074, "40m"), (14.074, "20m")],
)
def test_frequency_maps_to_band(freq_mhz: float, band: str) -> None:
    coordinator = PSKReporterCoordinator.__new__(PSKReporterCoordinator)
    assert coordinator._get_band_from_frequency(freq_mhz) == band


async def _created_entities(hass: HomeAssistant, monitor_type: str) -> list:
    entry = MockConfigEntry(domain=DOMAIN, data={CONF_CALLSIGN: "W1ABC"})
    entry.add_to_hass(hass)
    coordinator = MagicMock()
    coordinator.monitor_type = monitor_type
    coordinator.entry = entry
    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = coordinator
    created: list = []
    await sensor_module.async_setup_entry(hass, entry, created.extend)
    return created


async def test_personal_mode_creates_five_sensors_per_band(
    hass: HomeAssistant, enable_integration: None
) -> None:
    created = await _created_entities(hass, "personal")
    per_band = [e for e in created if isinstance(e, sensor_module.PSKReporterPersonalBandSensor)]
    assert len(per_band) == len(HF_BANDS) * len(sensor_module.PERSONAL_BAND_METRICS) == 55
    assert len(created) == 87


async def test_global_mode_creates_one_sensor_per_band(
    hass: HomeAssistant, enable_integration: None
) -> None:
    created = await _created_entities(hass, MONITOR_GLOBAL)
    per_band = [e for e in created if isinstance(e, sensor_module.PSKReporterBandSensor)]
    assert len(per_band) == len(HF_BANDS) == 11
    assert len(created) == 26


async def test_shutdown_disconnects_once_and_can_repeat(
    hass: HomeAssistant, enable_integration: None
) -> None:
    entry = MockConfigEntry(domain=DOMAIN, data={CONF_CALLSIGN: "W1ABC"})
    entry.add_to_hass(hass)
    coordinator = PSKReporterCoordinator(hass, entry)
    client = MagicMock()
    coordinator._mqtt_client = client

    await coordinator.async_shutdown()
    await coordinator.async_shutdown()  # Home Assistant may call it twice

    client.loop_stop.assert_called_once()
    client.disconnect.assert_called_once()
    assert coordinator._shutdown_requested is True


def _personal_band_sensor(band: str, metric: str, stats: BandStats | None):
    coordinator = MagicMock()
    coordinator.data.band_stats = {band: stats} if stats is not None else {}
    sensor = sensor_module.PSKReporterPersonalBandSensor.__new__(
        sensor_module.PSKReporterPersonalBandSensor
    )
    sensor.coordinator = coordinator
    sensor._band = band
    sensor._metric = metric
    return sensor


def test_60m_sensors_report_the_band_statistics() -> None:
    stats = BandStats(
        spots=7, avg_snr=-11.5, max_distance_km=8123, unique_stations=5, unique_countries=3
    )
    values = {
        metric: _personal_band_sensor("60m", metric, stats).native_value
        for metric in sensor_module.PERSONAL_BAND_METRICS
    }
    assert values == {
        "spots": 7,
        "avg_snr": -11.5,
        "max_distance": 8123,
        "unique_stations": 5,
        "unique_countries": 3,
    }


def test_average_snr_of_zero_is_a_value_when_there_are_spots() -> None:
    stats = BandStats(spots=2, avg_snr=0.0, max_distance_km=4000)
    assert _personal_band_sensor("60m", "avg_snr", stats).native_value == 0.0


def test_band_without_spots_reports_no_average_or_distance() -> None:
    empty = BandStats()
    assert _personal_band_sensor("60m", "avg_snr", empty).native_value is None
    assert _personal_band_sensor("60m", "max_distance", empty).native_value is None
    assert _personal_band_sensor("60m", "spots", empty).native_value == 0
    assert _personal_band_sensor("60m", "spots", None).native_value == 0
    assert _personal_band_sensor("60m", "avg_snr", None).native_value is None


def test_production_heatmap_has_a_60m_column_and_counts_it() -> None:
    coordinator = PSKReporterCoordinator.__new__(PSKReporterCoordinator)
    hour_key = datetime.now(UTC).strftime("%Y-%m-%d-%H")
    coordinator._hourly_counts = {hour_key: {"60m": 4, "20m": 9}}

    heatmap = coordinator._build_activity_heatmap()

    assert len(heatmap) == 24
    assert all(list(columns) == HF_BANDS for columns in heatmap.values())
    assert sum(columns["60m"] for columns in heatmap.values()) == 4
    assert sum(columns["20m"] for columns in heatmap.values()) == 9


async def test_shutdown_runs_the_base_class_shutdown(
    hass: HomeAssistant, enable_integration: None
) -> None:
    """The base class is what cancels the scheduled refresh."""
    entry = MockConfigEntry(domain=DOMAIN, data={CONF_CALLSIGN: "W1ABC"})
    entry.add_to_hass(hass)
    coordinator = PSKReporterCoordinator(hass, entry)
    with patch.object(DataUpdateCoordinator, "async_shutdown", AsyncMock()) as base:
        await coordinator.async_shutdown()
    base.assert_awaited_once()


def test_per_band_unique_ids_are_built_from_the_band_name() -> None:
    """Existing entities keep their identity when a band is inserted mid-list."""
    coordinator = MagicMock()
    coordinator.callsign = "W1ABC"
    ids = {
        band: sensor_module.PSKReporterPersonalBandSensor(coordinator, band, "spots").unique_id
        for band in HF_BANDS
    }
    assert len(set(ids.values())) == len(HF_BANDS)
    for band, unique_id in ids.items():
        assert f"_band_{band}_spots" in unique_id
    global_ids = {
        band: sensor_module.PSKReporterBandSensor(coordinator, band).unique_id
        for band in HF_BANDS
    }
    for band, unique_id in global_ids.items():
        assert unique_id.endswith(f"band_{band}")


def test_band_filter_offers_60m() -> None:
    """The options form builds its band choices from the same list."""
    from custom_components.pskr import config_flow

    assert config_flow.HF_BANDS is HF_BANDS
    assert "60m" in config_flow.HF_BANDS
