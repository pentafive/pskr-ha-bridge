"""Shared fixtures for pskr tests."""
from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest


from custom_components.pskr.service_status import ServiceStatusMonitor

# The real method, for the tests that fake the HTTP session instead
REAL_SERVICE_FETCH = ServiceStatusMonitor._async_fetch


@pytest.fixture(autouse=True)
def no_service_status_fetch():
    """The feed's status file is never fetched from a test."""
    with patch(
        "custom_components.pskr.service_status.ServiceStatusMonitor._async_fetch",
        AsyncMock(),
    ) as fetch:
        yield fetch


@pytest.fixture
def enable_integration(enable_custom_integrations: None) -> None:
    """Let Home Assistant load the integration from custom_components/."""
    return
