"""v2.8.0: sampling rules, the sampled global feed, receiver info, service status."""
from __future__ import annotations

import asyncio
import json
import time
from unittest.mock import AsyncMock, MagicMock, patch

import aiohttp
import pytest
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.pskr import sensor as sensor_module
from custom_components.pskr import service_status as service
from custom_components.pskr.const import (
    CONF_CALLSIGN,
    CONF_GLOBAL_FEED,
    CONF_SAMPLE_RATE,
    CONF_SERVICE_STATUS,
    DOMAIN,
    GLOBAL_FEED_FULL,
    GLOBAL_SAMPLED_TOPICS,
    GLOBAL_TOPICS,
    MONITOR_GLOBAL,
    SERVICE_STATUS_INTERVAL,
    SERVICE_STATUS_URL,
    VERSION,
)
from custom_components.pskr.coordinator import PSKReporterCoordinator
from custom_components.pskr.service_status import ServiceStatus, ServiceStatusMonitor, evaluate

from .conftest import REAL_SERVICE_FETCH

SPOT = {"sq": 1, "f": 14075528, "md": "FT8", "rp": 4, "t": 1795388487, "t_tx": 1795388475,
        "sc": "PP2CS", "sl": "GH53nw76", "rc": "W1ABC", "rl": "EN41WT", "sa": 108, "ra": 291,
        "b": "20m"}


def _message(topic: str, payload: dict | bytes) -> MagicMock:
    msg = MagicMock()
    msg.topic = topic
    msg.payload = payload if isinstance(payload, bytes) else json.dumps(payload).encode()
    return msg


@pytest.fixture
def feed():
    """Deliver messages to a coordinator as the MQTT thread would."""
    with patch("custom_components.pskr.coordinator.asyncio.run_coroutine_threadsafe", MagicMock()):

        def deliver(coordinator: PSKReporterCoordinator, topic: str, payload: dict | bytes) -> None:
            coordinator.async_request_refresh = MagicMock()
            coordinator._on_message(None, None, _message(topic, payload))

        yield deliver


def _personal(hass: HomeAssistant, options: dict | None = None) -> PSKReporterCoordinator:
    entry = MockConfigEntry(domain=DOMAIN, data={CONF_CALLSIGN: "W1ABC"}, options=options or {})
    entry.add_to_hass(hass)
    return PSKReporterCoordinator(hass, entry)


def _global(hass: HomeAssistant, options: dict | None = None) -> PSKReporterCoordinator:
    entry = MockConfigEntry(
        domain=DOMAIN, data={CONF_CALLSIGN: "", "monitor_type": MONITOR_GLOBAL}, options=options or {}
    )
    entry.add_to_hass(hass)
    return PSKReporterCoordinator(hass, entry)


# ---------- sampling ----------


@pytest.mark.parametrize("options", [{}, {CONF_SAMPLE_RATE: 10}, {CONF_SAMPLE_RATE: 100}])
def test_personal_monitor_processes_every_spot(
    hass: HomeAssistant, enable_integration: None, feed, options: dict
) -> None:
    """A sample rate saved by an earlier version must not drop a personal monitor's spots."""
    coordinator = _personal(hass, options)
    for n in range(20):
        feed(coordinator, "pskr/filter/v2/20m/FT8/PP2CS/W1ABC/GH53/EN41/108/291", {**SPOT, "sq": n})
    assert len(coordinator._spots) == 20
    assert coordinator._health.sequence_gaps == 0


def test_global_monitor_defaults_to_the_sampled_feed(
    hass: HomeAssistant, enable_integration: None, feed
) -> None:
    coordinator = _global(hass)
    coordinator._mqtt_client = MagicMock()
    coordinator._subscribe_topics()
    topics = [c.args[0] for c in coordinator._mqtt_client.subscribe.call_args_list]
    assert topics == GLOBAL_SAMPLED_TOPICS == ["pskr/filter/v2raw_1pc/#"]

    # the broker has already sampled: every message received is counted
    for n in range(20):
        feed(coordinator, "pskr/filter/v2raw_1pc/20m/FT8/A/B/C/D/1/2", {**SPOT, "sq": n * 100})
    data = coordinator._calculate_statistics()
    assert data.total_spots == 20
    assert data.sample_rate == 100
    assert data.global_feed == "sampled"
    assert data.health.sequence_gaps == 0  # gaps of 100 are the sampling, not loss


def test_global_monitor_full_feed_keeps_local_sampling(
    hass: HomeAssistant, enable_integration: None, feed
) -> None:
    coordinator = _global(hass, {CONF_GLOBAL_FEED: GLOBAL_FEED_FULL, CONF_SAMPLE_RATE: 10})
    coordinator._mqtt_client = MagicMock()
    coordinator._subscribe_topics()
    topics = [c.args[0] for c in coordinator._mqtt_client.subscribe.call_args_list]
    assert topics == GLOBAL_TOPICS
    for n in range(20):
        feed(coordinator, "pskr/filter/v2/20m/FT8/A/B/C/D/1/2", {**SPOT, "sq": n})
    data = coordinator._calculate_statistics()
    assert data.total_spots == 2
    assert data.sample_rate == 10
    assert data.global_feed == "full"
    # Global Spots counts what arrived, not what was processed
    spots = next(d for d in sensor_module.GLOBAL_SENSOR_DESCRIPTIONS if d.key == "global_spots_sampled")
    assert spots.value_fn(data) == 20
    assert spots.attr_fn(data)["processed_messages"] == 2


def test_unknown_band_is_counted_but_never_the_busiest(
    hass: HomeAssistant, enable_integration: None, feed
) -> None:
    coordinator = _global(hass)
    for _ in range(3):
        feed(coordinator, "pskr/filter/v2raw_1pc/UNKNOWN/FT8/A/B/C/D/1/2", {**SPOT, "b": "UNKNOWN"})
    feed(coordinator, "pskr/filter/v2raw_1pc/40m/FT8/A/B/C/D/1/2", {**SPOT, "b": "40m"})
    data = coordinator._calculate_statistics()
    assert data.total_spots == 4
    assert data.most_active_band == "40m"
    assert "UNKNOWN" not in data.band_counts


# ---------- receiver info ----------

RXINFO = {"call": "W1ABC", "antenna": "OCF at 40 feet", "rig": "Icom IC-7600",
          "decoder": "WSJT-X v2.6.1", "grid": "FN42", "time_start": 0, "ts": 1782438765}


def _receiver_sensor(data) -> tuple[str, dict]:
    description = sensor_module.RECEIVER_SENSOR_DESCRIPTIONS[0]
    return description.value_fn(data), description.attr_fn(data)


def test_receiver_info_is_stored_and_is_not_a_spot(
    hass: HomeAssistant, enable_integration: None, feed
) -> None:
    coordinator = _personal(hass)
    feed(coordinator, "pskr/rxinfo/W1ABC", RXINFO)

    assert coordinator._receiver_info == RXINFO
    assert coordinator._health.total_messages == 0
    assert coordinator._health.parse_errors == 0
    assert coordinator._hourly_counts == {}
    assert coordinator._spots == []
    coordinator.async_request_refresh.assert_called_once()


def test_empty_receiver_info_means_no_longer_listed(
    hass: HomeAssistant, enable_integration: None, feed
) -> None:
    coordinator = _personal(hass)
    feed(coordinator, "pskr/rxinfo/W1ABC", RXINFO)
    feed(coordinator, "pskr/rxinfo/W1ABC", b"")
    assert coordinator._receiver_info is None
    assert coordinator._health.parse_errors == 0


@pytest.mark.parametrize("raw", [b"not json", b"[1, 2]", b"\xff\xfe"])
def test_unreadable_receiver_info_keeps_the_last_good_one(
    hass: HomeAssistant, enable_integration: None, feed, raw: bytes
) -> None:
    coordinator = _personal(hass)
    feed(coordinator, "pskr/rxinfo/W1ABC", RXINFO)
    feed(coordinator, "pskr/rxinfo/W1ABC", raw)
    assert coordinator._receiver_info == RXINFO


async def test_receiver_sensor_shows_what_is_listed(
    hass: HomeAssistant, enable_integration: None, feed
) -> None:
    coordinator = _personal(hass, {CONF_SERVICE_STATUS: False})
    feed(coordinator, "pskr/rxinfo/W1ABC", RXINFO)
    value, attrs = _receiver_sensor(await coordinator._async_update_data())
    assert value == "WSJT-X v2.6.1"
    assert attrs["listed"] is True
    assert attrs["antenna"] == "OCF at 40 feet"
    assert attrs["rig"] == "Icom IC-7600"
    assert attrs["grid"] == "FN42"
    assert attrs["reports_transmission_start"] is False
    assert attrs["snapshot_at"].startswith("2026-")

    feed(coordinator, "pskr/rxinfo/W1ABC", {**RXINFO, "decoder": "", "antenna": "", "time_start": 1})
    value, attrs = _receiver_sensor(await coordinator._async_update_data())
    assert value == "Listed"
    assert attrs["antenna"] is None
    assert attrs["reports_transmission_start"] is True

    feed(coordinator, "pskr/rxinfo/W1ABC", b"")
    value, attrs = _receiver_sensor(await coordinator._async_update_data())
    assert value == "Not listed"
    assert attrs == {"listed": False}


# ---------- service status ----------

COLUMNS = ["t", "upstream", "ingester", "hub", "london", "dallas"]
NOW = 1_797_800_000.0


def _doc(row: list, generated: float = NOW - 30, columns: list[str] | None = None) -> dict:
    return {"generated": generated, "columns": columns or COLUMNS, "pskr_connected": 1,
            "rows": [[NOW - 120, 500.0, 1, 500, 500, 500], row]}


@pytest.mark.parametrize(
    ("row", "state"),
    [
        ([NOW - 60, 451.9, 1, 380, 380, 380], "ok"),
        ([NOW - 60, 451.9, 1, 380, 0, 380], "degraded"),
        ([NOW - 60, 451.9, 1, 380, 380, None], "degraded"),
        ([NOW - 60, 451.9, 1, 380, 0, 0], "delivery_fault"),
        ([NOW - 60, 451.9, 1, 0, 0, 0], "delivery_fault"),
        ([NOW - 60, 451.9, 1, None, 380, 380], "delivery_fault"),
        ([NOW - 60, 0.4, 1, 0, 0, 0], "no_upstream"),
        ([NOW - 60, 451.9, 0, 380, 380, 380], "ingester_fault"),
        ([NOW - 60, 20.0, 1, 0, 0, 0], "ok"),          # too little upstream to prove a fault
        ([NOW - 60, 451.9, 1, 30, 0, 30], "ok"),       # too little at the hub to blame a server
        ([NOW - 60, None, 1, 380, 380, 380], "ok"),    # no upstream figure is not a fault
    ],
)
def test_status_rules_match_the_feed_status_page(row: list, state: str) -> None:
    assert evaluate(_doc(row), NOW).state == state


def test_status_reading_carries_the_rates() -> None:
    reading = evaluate(_doc([NOW - 60, 451.9, 1, 380, 370, 360]), NOW)
    assert (reading.upstream_rate, reading.hub_rate, reading.london_rate, reading.dallas_rate) == (
        451.9, 380.0, 370.0, 360.0)
    assert reading.generated == NOW - 30
    assert reading.checked == NOW


def test_old_status_file_is_not_trusted() -> None:
    assert evaluate(_doc([NOW - 600, 451.9, 1, 380, 380, 380], generated=NOW - 241), NOW).state == "unknown"
    assert evaluate(_doc([NOW - 60, 451.9, 1, 380, 380, 380], generated=NOW - 239), NOW).state == "ok"


def test_a_number_that_is_not_finite_is_no_reading() -> None:
    reading = evaluate(_doc([NOW - 60, float("inf"), 1, float("nan"), 380, 380]), NOW)
    assert reading.upstream_rate is None
    assert reading.hub_rate is None
    assert reading.state == "delivery_fault"  # same as the page: no hub figure


def test_a_number_too_large_for_a_float_is_no_reading() -> None:
    reading = evaluate(_doc([NOW - 60, 10**400, 1, 380, 380, 380]), NOW)
    assert reading.upstream_rate is None
    assert reading.state == "ok"


async def test_a_file_that_cannot_be_interpreted_leaves_the_monitor_working(hass: HomeAssistant) -> None:
    monitor = ServiceStatusMonitor(hass)
    session = MagicMock()
    session.get = MagicMock(side_effect=lambda *a, **k: _Response({"columns": COLUMNS, "rows": [[1, 2, 3, 4, 5, 6]]}))
    with (
        patch("custom_components.pskr.service_status.async_get_clientsession", return_value=session),
        patch.object(ServiceStatusMonitor, "_async_fetch", REAL_SERVICE_FETCH),
        patch("custom_components.pskr.service_status.evaluate", side_effect=RuntimeError("unexpected")),
    ):
        monitor.async_get()
        await _settle(monitor)
    assert monitor._task.exception() is None
    assert monitor.status.state == "unknown"


def test_columns_are_read_by_name() -> None:
    row = [380, NOW - 60, 380, 1, 380, 451.9]
    columns = ["dallas", "t", "hub", "ingester", "london", "upstream"]
    assert evaluate(_doc(row, columns=columns), NOW).state == "ok"
    assert evaluate(_doc(row, columns=columns), NOW).upstream_rate == 451.9


@pytest.mark.parametrize(
    "document",
    [None, {}, [], "text", {"columns": COLUMNS, "rows": []}, {"columns": COLUMNS, "rows": [[1]]},
     {"columns": ["t", "upstream"], "rows": [[NOW, 400]], "generated": NOW},
     {"columns": COLUMNS, "rows": [["a", "b", "c", "d", "e", "f"]], "generated": "x"}],
)
def test_unexpected_status_file_is_unknown_not_an_error(document) -> None:
    assert evaluate(document, NOW).state == "unknown"


class _Response:
    def __init__(self, document) -> None:
        self._document = document

    async def __aenter__(self):
        await asyncio.sleep(0)  # a real request gives up control at least once
        return self

    async def __aexit__(self, *_exc) -> None:
        return None

    def raise_for_status(self) -> None:
        return None

    async def json(self, content_type=None):
        return self._document


async def _settle(monitor: ServiceStatusMonitor) -> None:
    if monitor._task is not None:
        await monitor._task


async def test_monitor_reads_the_file_once_per_interval_for_all_monitors(hass: HomeAssistant) -> None:
    session = MagicMock()
    session.get = MagicMock(
        side_effect=lambda *a, **k: _Response(_doc([time.time() - 60, 451.9, 1, 380, 380, 380], time.time() - 30))
    )
    monitor = service.async_get_monitor(hass)
    assert service.async_get_monitor(hass) is monitor  # one for the whole instance

    with (
        patch("custom_components.pskr.service_status.async_get_clientsession", return_value=session),
        patch.object(ServiceStatusMonitor, "_async_fetch", REAL_SERVICE_FETCH),
    ):
        # Several monitors ask in the same moment, before the read has finished
        first = [monitor.async_get() for _ in range(5)]
        assert {reading.state for reading in first} == {"unknown"}  # nothing waits for the network
        await _settle(monitor)
        assert monitor.async_get().state == "ok"
        assert session.get.call_count == 1
        assert session.get.call_args.args[0] == SERVICE_STATUS_URL
        assert session.get.call_args.kwargs["headers"]["User-Agent"] == f"pskr-ha-bridge/{VERSION}"

        monitor._next_fetch = 0.0  # the interval has passed
        monitor.async_get()
        monitor.async_get()
        await _settle(monitor)
        assert session.get.call_count == 2


async def test_monitor_does_not_start_a_second_read_while_one_is_running(hass: HomeAssistant) -> None:
    monitor = ServiceStatusMonitor(hass)
    started = 0
    release = asyncio.Event()

    async def slow_fetch(_self) -> None:
        nonlocal started
        started += 1
        await release.wait()

    with patch.object(ServiceStatusMonitor, "_async_fetch", slow_fetch):
        monitor.async_get()
        await asyncio.sleep(0)
        monitor._next_fetch = 0.0  # due again, but the first read is still out
        monitor.async_get()
        await asyncio.sleep(0)
        assert started == 1
        release.set()
        await _settle(monitor)


class _FailingResponse(_Response):
    def __init__(self, error: Exception) -> None:
        super().__init__(None)
        self._error = error

    def raise_for_status(self) -> None:
        if isinstance(self._error, aiohttp.ClientError):
            raise self._error

    async def json(self, content_type=None):
        raise self._error


@pytest.mark.parametrize(
    "failure",
    ["timeout", "http_500", "not_json", "unexpected"],
)
async def test_monitor_failure_keeps_the_last_reading_and_waits(hass: HomeAssistant, failure: str) -> None:
    monitor = ServiceStatusMonitor(hass)
    monitor._status = ServiceStatus(state="ok", checked=time.time())
    monitor._read_at = time.monotonic()
    session = MagicMock()
    if failure == "timeout":
        session.get = MagicMock(side_effect=TimeoutError())
    elif failure == "http_500":
        session.get = MagicMock(side_effect=lambda *a, **k: _FailingResponse(aiohttp.ClientError("500")))
    elif failure == "not_json":
        session.get = MagicMock(side_effect=lambda *a, **k: _FailingResponse(ValueError("not json")))
    else:
        session.get = MagicMock(side_effect=lambda *a, **k: _FailingResponse(RecursionError("too deep")))
    with (
        patch("custom_components.pskr.service_status.async_get_clientsession", return_value=session),
        patch.object(ServiceStatusMonitor, "_async_fetch", REAL_SERVICE_FETCH),
    ):
        monitor.async_get()
        await _settle(monitor)
        assert monitor._task.exception() is None
        assert monitor.async_get().state == "ok"
        await _settle(monitor)
    assert session.get.call_count == 1  # no retry until the interval has passed
    assert monitor._next_fetch > time.monotonic() + SERVICE_STATUS_INTERVAL - 5
    # a failed read does not make the old reading any younger
    monitor._read_at = time.monotonic() - 3 * SERVICE_STATUS_INTERVAL - 1
    monitor._next_fetch = 0.0
    with (
        patch("custom_components.pskr.service_status.async_get_clientsession", return_value=session),
        patch.object(ServiceStatusMonitor, "_async_fetch", REAL_SERVICE_FETCH),
    ):
        monitor.async_get()
        await _settle(monitor)
    assert monitor.status.state == "unknown"


def test_reading_that_can_no_longer_be_refreshed_becomes_unknown(hass: HomeAssistant) -> None:
    monitor = ServiceStatusMonitor(hass)
    monitor._status = ServiceStatus(state="ok", checked=time.time())
    monitor._read_at = time.monotonic() - 3 * SERVICE_STATUS_INTERVAL - 1
    assert monitor.status.state == "unknown"
    monitor._read_at = time.monotonic() - SERVICE_STATUS_INTERVAL
    assert monitor.status.state == "ok"
    # the age is measured on the monotonic clock: a wall-clock step changes nothing
    with patch("custom_components.pskr.service_status.time.time", return_value=time.time() + 86400):
        assert monitor.status.state == "ok"


async def test_service_sensors_follow_the_reading(hass: HomeAssistant, enable_integration: None) -> None:
    coordinator = _personal(hass)
    reading = ServiceStatus(state="degraded", upstream_rate=451.9, hub_rate=380.0, london_rate=0.0,
                            dallas_rate=380.0, generated=NOW - 30, checked=NOW)
    coordinator._service_monitor = MagicMock()
    coordinator._service_monitor.async_get = MagicMock(return_value=reading)
    data = await coordinator._async_update_data()
    status, rate = sensor_module.SERVICE_SENSOR_DESCRIPTIONS
    assert status.value_fn(data) == "degraded"
    assert status.value_fn(data) in status.options
    assert status.attr_fn(data)["london_spots_per_second"] == 0.0
    assert status.attr_fn(data)["source"] == SERVICE_STATUS_URL
    assert rate.value_fn(data) == 451.9

    coordinator._service_monitor.async_get = MagicMock(return_value=ServiceStatus(upstream_rate=12.0))
    data = await coordinator._async_update_data()
    assert status.value_fn(data) is None  # Home Assistant's own "Unknown"
    assert "unknown" not in status.options
    assert rate.value_fn(data) is None  # an old or unreadable file's rate is not shown


async def test_service_check_can_be_switched_off(hass: HomeAssistant, enable_integration: None) -> None:
    coordinator = _personal(hass, {CONF_SERVICE_STATUS: False})
    coordinator._service_monitor = MagicMock()
    coordinator._service_monitor.async_get = MagicMock()
    data = await coordinator._async_update_data()
    coordinator._service_monitor.async_get.assert_not_called()
    status, rate = sensor_module.SERVICE_SENSOR_DESCRIPTIONS
    assert status.value_fn(data) is None
    assert status.attr_fn(data) == {}
    assert rate.value_fn(data) is None


# ---------- options form ----------


async def _option_keys(hass: HomeAssistant, entry: MockConfigEntry) -> set[str]:
    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["type"] is FlowResultType.FORM
    return {str(key) for key in result["data_schema"].schema}


async def test_personal_options_have_no_sample_rate(hass: HomeAssistant, enable_integration: None) -> None:
    entry = MockConfigEntry(domain=DOMAIN, data={CONF_CALLSIGN: "W1ABC", "monitor_type": "personal"})
    entry.add_to_hass(hass)
    keys = await _option_keys(hass, entry)
    assert CONF_SAMPLE_RATE not in keys
    assert CONF_GLOBAL_FEED not in keys
    assert CONF_SERVICE_STATUS in keys
    assert "band_filter" in keys


async def test_global_options_offer_the_feed_and_sample_rate(hass: HomeAssistant, enable_integration: None) -> None:
    entry = MockConfigEntry(domain=DOMAIN, data={CONF_CALLSIGN: "", "monitor_type": MONITOR_GLOBAL})
    entry.add_to_hass(hass)
    keys = await _option_keys(hass, entry)
    assert {CONF_GLOBAL_FEED, CONF_SAMPLE_RATE, CONF_SERVICE_STATUS} <= keys
    assert "band_filter" not in keys


def test_device_version_comes_from_one_place() -> None:
    manifest = json.loads(
        (__import__("pathlib").Path(sensor_module.__file__).parent / "manifest.json").read_text()
    )
    assert manifest["version"] == VERSION


# ---------- found in review ----------


def _global_sensor(key: str):
    return next(d for d in sensor_module.GLOBAL_SENSOR_DESCRIPTIONS if d.key == key)


def test_global_sensors_never_show_unknown_as_the_busiest(
    hass: HomeAssistant, enable_integration: None, feed
) -> None:
    """The sensors, not only the coordinator's figures."""
    coordinator = _global(hass)
    for _ in range(3):
        feed(coordinator, "pskr/filter/v2raw_1pc/UNKNOWN/UNKNOWN/A/B/C/D/1/2", {**SPOT, "b": "UNKNOWN", "md": "UNKNOWN"})
    feed(coordinator, "pskr/filter/v2raw_1pc/40m/WSPR/A/B/C/D/1/2", {**SPOT, "b": "40m", "md": "WSPR"})
    data = coordinator._calculate_statistics()

    assert _global_sensor("global_most_active_band").value_fn(data) == "40m"
    assert _global_sensor("global_most_active_mode").value_fn(data) == "WSPR"
    assert data.mode_counts == {"Unknown": 3, "WSPR": 1}
    assert data.band_counts == {"Unknown": 3, "40m": 1}
    spots = _global_sensor("global_spots_sampled")
    assert spots.value_fn(data) == 4  # every message received
    assert spots.attr_fn(data)["sample_rate"] == "1:100"
    assert spots.attr_fn(data)["feed"] == "sampled"


def test_global_sensors_with_nothing_counted(hass: HomeAssistant, enable_integration: None) -> None:
    data = _global(hass)._calculate_statistics()
    assert _global_sensor("global_most_active_band").value_fn(data) == "Unknown"
    assert _global_sensor("global_most_active_mode").value_fn(data) == "Unknown"


@pytest.mark.parametrize(
    ("kind", "options", "tracked"),
    [
        ("personal", {}, False),
        ("personal", {CONF_SAMPLE_RATE: 10}, False),
        ("personal", {CONF_SAMPLE_RATE: 1}, True),   # as before for anyone who chose 1
        ("global", {}, False),
        ("global", {CONF_SAMPLE_RATE: 1}, False),    # sampled feed: gaps are the sampling
        ("global", {CONF_GLOBAL_FEED: GLOBAL_FEED_FULL, CONF_SAMPLE_RATE: 1}, True),
        ("global", {CONF_GLOBAL_FEED: GLOBAL_FEED_FULL, CONF_SAMPLE_RATE: 10}, False),
    ],
)
def test_sequence_gaps_are_looked_for_only_where_they_were(
    hass: HomeAssistant, enable_integration: None, feed, kind: str, options: dict, tracked: bool
) -> None:
    coordinator = _personal(hass, options) if kind == "personal" else _global(hass, options)
    topic = "pskr/filter/v2/20m/FT8/PP2CS/W1ABC/GH53/EN41/108/291"
    for sq in (100, 105, 110, 115, 120, 125, 130, 135, 140, 145, 150):
        feed(coordinator, topic, {**SPOT, "sq": sq})
    assert (coordinator._health.sequence_gaps > 0) is tracked


def test_receiver_info_is_dropped_when_the_connection_comes_back(
    hass: HomeAssistant, enable_integration: None, feed
) -> None:
    """A station delisted while we were disconnected sends nothing on reconnect."""
    coordinator = _personal(hass)
    coordinator._mqtt_client = MagicMock()
    feed(coordinator, "pskr/rxinfo/W1ABC", RXINFO)
    assert coordinator._receiver_info == RXINFO

    coordinator._on_connect(coordinator._mqtt_client, None, {}, 0, None)

    assert coordinator._receiver_info is None
    topics = [c.args[0] for c in coordinator._mqtt_client.subscribe.call_args_list]
    assert "pskr/rxinfo/W1ABC" in topics  # and the retained message is asked for again

    feed(coordinator, "pskr/rxinfo/W1ABC", RXINFO)  # the broker sends it again
    assert coordinator._receiver_info == RXINFO


@pytest.mark.parametrize(
    ("info", "expected"),
    [
        ({**RXINFO, "decoder": "x" * 400}, ("x" * 255, False, True)),
        ({k: v for k, v in RXINFO.items() if k != "time_start"}, ("WSJT-X v2.6.1", None, True)),
        ({**RXINFO, "time_start": True, "ts": True}, ("WSJT-X v2.6.1", None, False)),
        ({**RXINFO, "ts": 10**18}, ("WSJT-X v2.6.1", False, False)),
        ({**RXINFO, "decoder": None, "ts": "soon"}, ("Listed", False, False)),
    ],
)
async def test_receiver_sensor_accepts_whatever_the_feed_sends(
    hass: HomeAssistant, enable_integration: None, feed, info: dict, expected: tuple
) -> None:
    coordinator = _personal(hass, {CONF_SERVICE_STATUS: False})
    feed(coordinator, "pskr/rxinfo/W1ABC", info)
    value, attrs = _receiver_sensor(await coordinator._async_update_data())
    assert value == expected[0]
    assert len(value) <= 255
    assert attrs["reports_transmission_start"] is expected[1]
    if expected[2]:
        assert attrs["snapshot_at"] == "2026-06-26T01:52:45+00:00"
    else:
        assert attrs["snapshot_at"] is None  # never a made-up time


async def test_global_entry_from_before_monitor_type_gets_the_global_options(
    hass: HomeAssistant, enable_integration: None
) -> None:
    entry = MockConfigEntry(domain=DOMAIN, data={CONF_CALLSIGN: ""})  # no monitor_type stored
    entry.add_to_hass(hass)
    keys = await _option_keys(hass, entry)
    assert {CONF_GLOBAL_FEED, CONF_SAMPLE_RATE} <= keys
    assert "band_filter" not in keys


async def test_no_status_read_is_started_while_home_assistant_stops(hass: HomeAssistant) -> None:
    monitor = ServiceStatusMonitor(hass)
    with patch.object(type(hass), "is_stopping", new_callable=lambda: property(lambda _self: True)):
        assert monitor.async_get().state == "unknown"
    assert monitor._task is None
