"""Fixtures shared by the tests."""
from __future__ import annotations

import pytest
from homeassistant.core import Event, HomeAssistant
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from pytest_homeassistant_custom_component.common import async_mock_service

from custom_components.window_airing.const import EVENT_ALERT, SIGNAL_SEASON

from .helpers import make_area


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    """Let Home Assistant load the integration under test."""


@pytest.fixture
def area_id(hass: HomeAssistant) -> str:
    """The monitored room."""
    return make_area(hass)


@pytest.fixture
def alerts(hass: HomeAssistant) -> list[Event]:
    """Every `window_airing_alert` event fired during the test."""
    events: list[Event] = []
    hass.bus.async_listen(EVENT_ALERT, events.append)
    return events


@pytest.fixture
def season_signals(hass: HomeAssistant) -> list[bool]:
    """One item each time the house tells the rooms its season or settings changed."""
    signals: list[bool] = []
    async_dispatcher_connect(hass, SIGNAL_SEASON, lambda: signals.append(True))
    return signals


@pytest.fixture
def climate_calls(hass: HomeAssistant) -> dict[str, list]:
    """Climate services, recorded instead of being run."""
    return {
        service: async_mock_service(hass, "climate", service)
        for service in (
            "turn_off",
            "turn_on",
            "set_hvac_mode",
            "set_temperature",
            "set_fan_mode",
            "set_preset_mode",
            "set_swing_mode",
        )
    }
