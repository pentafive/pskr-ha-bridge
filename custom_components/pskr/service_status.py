"""Service status of the mqtt.pskreporter.info feed, as its operator publishes it.

The feed's own status page reads one JSON file, refreshed once a minute, with a
row per minute: spots per second arriving from PSK Reporter, whether the
ingester is publishing, and what the hub and the two public servers (London and
Dallas) are delivering. This module reads that file and applies the same rules
as the status page, so a quiet feed can be told apart from a local fault.

The file is fetched at most once every SERVICE_STATUS_INTERVAL seconds for the
whole Home Assistant instance, however many monitors are configured.
"""
from __future__ import annotations

import asyncio
import logging
import math
import time
from dataclasses import dataclass
from typing import Any

import aiohttp
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .const import (
    DOMAIN,
    SERVICE_STATUS_INTERVAL,
    SERVICE_STATUS_TIMEOUT,
    SERVICE_STATUS_URL,
    VERSION,
)

_LOGGER = logging.getLogger(__name__)

STATE_OK = "ok"
STATE_DEGRADED = "degraded"
STATE_NO_UPSTREAM = "no_upstream"
STATE_DELIVERY_FAULT = "delivery_fault"
STATE_INGESTER_FAULT = "ingester_fault"
STATE_UNKNOWN = "unknown"

# What the sensor can show. STATE_UNKNOWN is not listed: the sensor then has
# no value, which Home Assistant shows as its own "Unknown".
SERVICE_STATES: list[str] = [
    STATE_OK,
    STATE_DEGRADED,
    STATE_NO_UPSTREAM,
    STATE_DELIVERY_FAULT,
    STATE_INGESTER_FAULT,
]

# The status page's own thresholds
ENOUGH_SPOTS_PER_SECOND = 50  # below this a silent stage proves nothing
STALE_AFTER_SECONDS = 240  # the file is rewritten every minute
_HASS_KEY = "service_status_monitor"


@dataclass(frozen=True)
class ServiceStatus:
    """One reading of the feed's service status."""

    state: str = STATE_UNKNOWN
    upstream_rate: float | None = None  # spots per second arriving from PSK Reporter
    hub_rate: float | None = None
    london_rate: float | None = None
    dallas_rate: float | None = None
    generated: float | None = None  # when the operator wrote the file (Unix seconds)
    checked: float = 0.0  # when we read it (Unix seconds)


def _number(value: Any) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    try:
        number = float(value)
    except OverflowError:  # an integer too large for a float
        return None
    return number if math.isfinite(number) else None


def evaluate(document: Any, now: float) -> ServiceStatus:
    """Turn the status file into a state, by the status page's rules.

    Anything unexpected in the file gives "unknown", never an error.
    """
    try:
        columns = list(document["columns"])
        row = document["rows"][-1]
        cell = {name: row[i] for i, name in enumerate(columns)}
        generated = _number(document.get("generated"))
        upstream = _number(cell.get("upstream"))
        ingester = _number(cell.get("ingester"))
        hub = _number(cell.get("hub"))
        london = _number(cell.get("london"))
        dallas = _number(cell.get("dallas"))
    except (KeyError, IndexError, TypeError, AttributeError):
        return ServiceStatus(checked=now)

    reading = {
        "upstream_rate": upstream,
        "hub_rate": hub,
        "london_rate": london,
        "dallas_rate": dallas,
        "generated": generated,
        "checked": now,
    }
    if not {"upstream", "ingester", "hub", "london", "dallas"} <= set(columns):
        return ServiceStatus(**reading)
    if generated is None or now - generated > STALE_AFTER_SECONDS:
        return ServiceStatus(**reading)

    # A stage reading zero is a fault only when the stage before it had
    # plenty to pass on.
    hub_bad = hub is None or (hub == 0 and upstream is not None and upstream >= ENOUGH_SPOTS_PER_SECOND)

    def leaf_bad(rate: float | None) -> bool:
        return rate is None or (rate == 0 and hub is not None and hub >= ENOUGH_SPOTS_PER_SECOND)

    if ingester != 1:
        state = STATE_INGESTER_FAULT
    elif upstream is not None and upstream < 1:
        state = STATE_NO_UPSTREAM
    elif hub_bad or (leaf_bad(london) and leaf_bad(dallas)):
        state = STATE_DELIVERY_FAULT
    elif leaf_bad(london) or leaf_bad(dallas):
        state = STATE_DEGRADED
    else:
        state = STATE_OK
    return ServiceStatus(state=state, **reading)


class ServiceStatusMonitor:
    """Reads the status file, shared by every monitor in this instance."""

    def __init__(self, hass: HomeAssistant) -> None:
        self._hass = hass
        self._status = ServiceStatus()
        self._read_at: float | None = None  # monotonic time of the last good read
        self._next_fetch = 0.0  # monotonic
        self._task: asyncio.Task | None = None

    @property
    def status(self) -> ServiceStatus:
        """Return the last reading, or "unknown" once it is too old to trust."""
        if self._read_at is not None and time.monotonic() - self._read_at > 3 * SERVICE_STATUS_INTERVAL:
            return ServiceStatus(checked=self._status.checked)
        return self._status

    def async_get(self) -> ServiceStatus:
        """Return the reading in hand and start a read of the file when one is due.

        Never waits for the network: the read runs in the background, so a
        slow or unreachable server cannot hold up setup or a sensor update.
        The new reading is picked up at the caller's next update.
        """
        fetching = self._task is not None and not self._task.done()
        if self._hass.is_stopping:
            return self.status  # no new work while Home Assistant shuts down
        if not fetching and time.monotonic() >= self._next_fetch:
            # Set first, so a failure waits a full interval as well
            self._next_fetch = time.monotonic() + SERVICE_STATUS_INTERVAL
            self._task = self._hass.async_create_background_task(
                self._async_fetch(), name="pskr service status"
            )
        return self.status

    async def _async_fetch(self) -> None:
        """Read and interpret the file. Nothing in it, or in reaching it, may raise.

        This runs as a background task with nobody awaiting it, and the file is
        outside our control, so every ordinary failure ends here. Cancellation
        (Home Assistant stopping) is not caught.
        """
        try:
            session = async_get_clientsession(self._hass)
            async with session.get(
                SERVICE_STATUS_URL,
                headers={"User-Agent": f"pskr-ha-bridge/{VERSION}"},
                timeout=aiohttp.ClientTimeout(total=SERVICE_STATUS_TIMEOUT),
            ) as response:
                response.raise_for_status()
                document = await response.json(content_type=None)
            status = evaluate(document, time.time())
        except Exception as err:  # noqa: BLE001
            _LOGGER.debug("Could not read the feed's service status: %s", err)
            return
        self._status = status
        self._read_at = time.monotonic()


def async_get_monitor(hass: HomeAssistant) -> ServiceStatusMonitor:
    """Return the one monitor for this Home Assistant instance."""
    store = hass.data.setdefault(f"{DOMAIN}_shared", {})
    if _HASS_KEY not in store:
        store[_HASS_KEY] = ServiceStatusMonitor(hass)
    return store[_HASS_KEY]
