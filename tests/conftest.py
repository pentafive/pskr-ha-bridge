"""Shared fixtures for pskr tests."""
from __future__ import annotations

import pytest


@pytest.fixture
def enable_integration(enable_custom_integrations: None) -> None:
    """Let Home Assistant load the integration from custom_components/."""
    return
