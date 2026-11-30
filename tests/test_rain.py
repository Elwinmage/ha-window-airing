"""Rain alert: a window left open while it rains."""
from __future__ import annotations

from homeassistant.core import HomeAssistant

from custom_components.window_airing.const import (
    ALERT_AIRING,
    ALERT_RAIN,
    CONF_RAIN_ALERT,
    CONF_RAIN_SENSOR,
)

from .helpers import (
    DOOR,
    RAIN,
    WINDOW,
    add_entity,
    coordinator_of,
    furnish,
    refresh,
    setup_room,
)


async def _rainy_room(hass: HomeAssistant, area_id: str, *, alert: bool = True):
    """A room that airs usefully (no airing alert) with a dry rain sensor."""
    furnish(hass, area_id, indoor="24.0")
    add_entity(hass, DOOR, "off", area_id=area_id, device_class="door")
    hass.states.async_set(RAIN, "off")
    return await setup_room(
        hass, area_id, data={CONF_RAIN_SENSOR: RAIN}, options={CONF_RAIN_ALERT: alert}
    )


async def _open(hass: HomeAssistant, entry, freezer, seconds: int = 301) -> dict:
    hass.states.async_set(WINDOW, "on", hass.states.get(WINDOW).attributes)
    await refresh(hass, entry)
    freezer.tick(seconds)
    return await refresh(hass, entry)


async def _rain(hass: HomeAssistant, entry, raining: bool = True) -> dict:
    hass.states.async_set(RAIN, "on" if raining else "off")
    return await refresh(hass, entry)


async def test_rain_alert(hass: HomeAssistant, area_id: str, freezer, alerts: list) -> None:
    entry = await _rainy_room(hass, area_id)
    await _open(hass, entry, freezer)
    assert alerts == []

    await _rain(hass, entry)

    assert len(alerts) == 1
    event = alerts[0].data
    assert event["type"] == ALERT_RAIN
    assert event["area_id"] == area_id
    assert event["window_ids"] == [WINDOW]
    assert event["windows"] == ["living room window"]
    assert event["reasons"] == []
    assert event["winter"] is False


async def test_rain_alert_is_optional(
    hass: HomeAssistant, area_id: str, freezer, alerts: list
) -> None:
    entry = await _rainy_room(hass, area_id, alert=False)
    await _open(hass, entry, freezer)

    data = await _rain(hass, entry)

    assert data["raining"] is True
    assert alerts == []


async def test_rain_alert_waits_for_the_notify_delay(
    hass: HomeAssistant, area_id: str, freezer, alerts: list
) -> None:
    entry = await _rainy_room(hass, area_id)
    await _rain(hass, entry)

    await _open(hass, entry, freezer, seconds=200)
    assert alerts == []

    freezer.tick(101)
    await refresh(hass, entry)
    assert [e.data["type"] for e in alerts] == [ALERT_RAIN]


async def test_one_rain_alert_per_shower(
    hass: HomeAssistant, area_id: str, freezer, alerts: list
) -> None:
    entry = await _rainy_room(hass, area_id)
    coordinator = coordinator_of(hass, entry)
    await _open(hass, entry, freezer)
    await _rain(hass, entry)
    assert len(alerts) == 1

    # Still raining, still open: nothing more.
    freezer.tick(1800)
    await refresh(hass, entry)
    assert len(alerts) == 1
    assert coordinator._rain_sent is True

    # The rain stops, then starts again.
    await _rain(hass, entry, False)
    assert coordinator._rain_sent is False
    await _rain(hass, entry)
    assert len(alerts) == 2


async def test_closing_rearms_the_rain_alert(
    hass: HomeAssistant, area_id: str, freezer, alerts: list
) -> None:
    entry = await _rainy_room(hass, area_id)
    coordinator = coordinator_of(hass, entry)
    await _open(hass, entry, freezer)
    await _rain(hass, entry)
    assert coordinator._rain_sent is True

    hass.states.async_set(WINDOW, "off")
    await refresh(hass, entry)
    assert coordinator._rain_sent is False

    await _open(hass, entry, freezer)
    assert len(alerts) == 2


async def test_rain_windows_are_all_the_open_ones(hass: HomeAssistant, area_id: str) -> None:
    entry = await _rainy_room(hass, area_id)
    coordinator = coordinator_of(hass, entry)
    await _rain(hass, entry)
    # Raining, but nothing is open.
    assert coordinator.alert_windows(ALERT_RAIN) == []

    hass.states.async_set(DOOR, "on", {"device_class": "door"})
    await refresh(hass, entry)

    # Known at once: the state does not wait for the notify delay.
    assert coordinator.alert_windows(ALERT_RAIN) == [DOOR]
    assert coordinator.alert_windows(ALERT_AIRING) == []

    await _rain(hass, entry, False)
    assert coordinator.alert_windows(ALERT_RAIN) == []
