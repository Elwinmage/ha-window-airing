"""Summer airing alert: when it fires, what it says, which windows it names."""
from __future__ import annotations

from homeassistant.core import HomeAssistant
from homeassistant.helpers import area_registry as ar

from custom_components.window_airing.const import (
    ALERT_AIRING,
    ALERT_RAIN,
    CONF_OVERRIDE_INDOOR,
    CONF_OVERRIDE_WINDOWS,
    CONF_THRESHOLD,
    CONF_USE_TREND,
    DOMAIN,
)
from custom_components.window_airing.coordinator import WindowAiringCoordinator

from .helpers import (
    DOOR,
    INDOOR,
    OUTDOOR,
    WINDOW,
    add_entity,
    coordinator_of,
    furnish,
    refresh,
    room_entry,
    setup_room,
)


async def _open(hass: HomeAssistant, entry, freezer, entity_id: str = WINDOW, seconds: int = 301):
    """Open a window, have the room see it, then leave it open for a while."""
    hass.states.async_set(entity_id, "on", hass.states.get(entity_id).attributes)
    await refresh(hass, entry)
    freezer.tick(seconds)
    return await refresh(hass, entry)


async def test_no_alert_while_airing_is_useful(
    hass: HomeAssistant, area_id: str, freezer, alerts: list
) -> None:
    furnish(hass, area_id, indoor="24.0")  # 4 °C warmer than outside
    entry = await setup_room(hass, area_id)

    data = await _open(hass, entry, freezer, seconds=3600)

    assert data["open_delayed_notify"] is True
    assert data["airing_reasons"] == []
    assert alerts == []


async def test_no_alert_before_the_notify_delay(
    hass: HomeAssistant, area_id: str, freezer, alerts: list
) -> None:
    furnish(hass, area_id, indoor="20.1")
    entry = await setup_room(hass, area_id)

    data = await _open(hass, entry, freezer, seconds=299)

    assert data["open_delayed_notify"] is False
    assert data["airing_reasons"] == []
    assert alerts == []


async def test_alert_when_the_delta_is_low(
    hass: HomeAssistant, area_id: str, freezer, alerts: list
) -> None:
    furnish(hass, area_id, indoor="20.1")
    entry = await setup_room(hass, area_id)

    data = await _open(hass, entry, freezer)

    assert data["airing_reasons"] == ["delta_low"]
    assert len(alerts) == 1
    assert alerts[0].data == {
        "entry_id": entry.entry_id,
        "type": ALERT_AIRING,
        "area_id": area_id,
        "area_name": "Living room",
        "delta": 0.1,
        "indoor": 20.1,
        "outdoor": 20.0,
        "windows": ["living room window"],
        "window_ids": [WINDOW],
        "reasons": ["delta_low"],
        "winter": False,
        "reminder": 0,
        "open_minutes": None,
    }


async def test_alert_right_at_the_notify_delay(
    hass: HomeAssistant, area_id: str, freezer, alerts: list
) -> None:
    furnish(hass, area_id, indoor="20.1")
    entry = await setup_room(hass, area_id)

    await _open(hass, entry, freezer, seconds=300)

    assert len(alerts) == 1


async def test_no_alert_right_at_the_threshold(
    hass: HomeAssistant, area_id: str, freezer, alerts: list
) -> None:
    furnish(hass, area_id, indoor="20.3")  # exactly the default threshold
    entry = await setup_room(hass, area_id)

    data = await _open(hass, entry, freezer)

    assert data["delta"] == 0.3
    assert data["airing_reasons"] == []
    assert alerts == []


async def test_equal_temperatures_are_a_low_delta(
    hass: HomeAssistant, area_id: str, freezer, alerts: list
) -> None:
    furnish(hass, area_id, indoor="20.0")
    entry = await setup_room(hass, area_id)

    await _open(hass, entry, freezer)

    assert [e.data["reasons"] for e in alerts] == [["delta_low"]]


async def test_alert_when_outside_is_warmer(
    hass: HomeAssistant, area_id: str, freezer, alerts: list
) -> None:
    furnish(hass, area_id, indoor="19.0")
    entry = await setup_room(hass, area_id)

    await _open(hass, entry, freezer)

    assert [e.data["reasons"] for e in alerts] == [["outdoor_warmer"]]


async def test_threshold_is_configurable(
    hass: HomeAssistant, area_id: str, freezer, alerts: list
) -> None:
    furnish(hass, area_id, indoor="21.0")
    entry = await setup_room(hass, area_id, options={CONF_THRESHOLD: 1.5})

    data = await _open(hass, entry, freezer)

    assert data["airing_reasons"] == ["delta_low"]
    assert len(alerts) == 1


async def test_no_alert_when_the_delta_is_unknown(
    hass: HomeAssistant, area_id: str, freezer, alerts: list
) -> None:
    furnish(hass, area_id)
    hass.states.async_set(OUTDOOR, "unavailable")
    entry = await setup_room(hass, area_id)

    data = await _open(hass, entry, freezer)

    assert data["delta"] is None
    assert data["airing_reasons"] == []
    assert alerts == []


async def _heat_up(hass: HomeAssistant, entry, freezer) -> dict:
    """Open the window, then let the room warm up minute after minute."""
    hass.states.async_set(WINDOW, "on", hass.states.get(WINDOW).attributes)
    data = await refresh(hass, entry)
    for temperature in (30.2, 30.4, 30.6, 30.8, 31.0, 31.2):
        hass.states.async_set(INDOOR, str(temperature), {"device_class": "temperature"})
        freezer.tick(60)
        data = await refresh(hass, entry)
    return data


async def test_alert_on_a_rising_temperature(
    hass: HomeAssistant, area_id: str, freezer, alerts: list
) -> None:
    furnish(hass, area_id, indoor="30.0")
    entry = await setup_room(hass, area_id, options={CONF_USE_TREND: True})

    data = await _heat_up(hass, entry, freezer)

    # The delta alone would say "keep airing".
    assert data["delta"] > 10
    assert data["trend_rising"] is True
    assert data["airing_reasons"] == ["trend_rising"]
    assert [e.data["reasons"] for e in alerts] == [["trend_rising"]]


async def test_rising_temperature_is_ignored_by_default(
    hass: HomeAssistant, area_id: str, freezer, alerts: list
) -> None:
    furnish(hass, area_id, indoor="30.0")
    entry = await setup_room(hass, area_id)

    data = await _heat_up(hass, entry, freezer)

    assert data["trend_rising"] is True
    assert data["airing_reasons"] == []
    assert alerts == []


async def test_reasons_add_up(hass: HomeAssistant, area_id: str, freezer) -> None:
    furnish(hass, area_id, indoor="30.0")
    hass.states.async_set(OUTDOOR, "35.0")
    entry = await setup_room(hass, area_id, options={CONF_USE_TREND: True})

    data = await _heat_up(hass, entry, freezer)

    assert data["airing_reasons"] == ["outdoor_warmer", "trend_rising"]


async def test_one_alert_per_opening(
    hass: HomeAssistant, area_id: str, freezer, alerts: list
) -> None:
    furnish(hass, area_id, indoor="20.1")
    entry = await setup_room(hass, area_id)
    coordinator = coordinator_of(hass, entry)

    await _open(hass, entry, freezer)
    assert len(alerts) == 1

    # Still open: nothing more is said.
    freezer.tick(1800)
    await refresh(hass, entry)
    assert len(alerts) == 1
    assert coordinator._airing_sent is True

    # Closing rearms the alert...
    hass.states.async_set(WINDOW, "off")
    await refresh(hass, entry)
    assert coordinator._airing_sent is False

    # ...which fires again on the next opening.
    await _open(hass, entry, freezer)
    assert len(alerts) == 2


async def test_alert_is_remembered_in_the_store(
    hass: HomeAssistant, area_id: str, freezer, hass_storage: dict
) -> None:
    furnish(hass, area_id, indoor="20.1")
    entry = await setup_room(hass, area_id)

    await _open(hass, entry, freezer)

    stored = hass_storage[f"{DOMAIN}_{entry.entry_id}"]["data"]
    assert stored["airing_sent"] is True
    assert stored["rain_sent"] is False
    assert list(stored["open_since"]) == [WINDOW]


async def test_alert_names_the_room_even_without_its_area(
    hass: HomeAssistant, area_id: str, freezer, alerts: list
) -> None:
    furnish(hass, area_id, indoor="20.1")
    # Overrides keep the room working once its area is gone.
    entry = await setup_room(
        hass,
        area_id,
        options={CONF_OVERRIDE_WINDOWS: [WINDOW], CONF_OVERRIDE_INDOOR: INDOOR},
    )
    ar.async_get(hass).async_delete(area_id)
    await hass.async_block_till_done()

    await _open(hass, entry, freezer)

    assert [e.data["area_name"] for e in alerts] == [area_id]


# ── which windows ────────────────────────────────────────────────────────────
async def test_alert_windows_are_all_the_open_ones_in_summer(
    hass: HomeAssistant, area_id: str, freezer
) -> None:
    furnish(hass, area_id, indoor="20.1")
    add_entity(hass, DOOR, "off", area_id=area_id, device_class="door")
    add_entity(hass, "binary_sensor.closed", "off", area_id=area_id, device_class="window")
    entry = await setup_room(hass, area_id)
    coordinator = coordinator_of(hass, entry)

    await _open(hass, entry, freezer)
    # Opened a moment ago: it lets the heat in just as much.
    hass.states.async_set(DOOR, "on", {"device_class": "door"})
    await refresh(hass, entry)

    assert coordinator.alert_windows(ALERT_AIRING) == [WINDOW, DOOR]
    # Not raining: the rain alert names nothing.
    assert coordinator.alert_windows(ALERT_RAIN) == []


async def test_no_alert_windows_without_an_alert(
    hass: HomeAssistant, area_id: str, freezer
) -> None:
    furnish(hass, area_id, indoor="24.0")
    entry = await setup_room(hass, area_id)

    await _open(hass, entry, freezer)

    assert coordinator_of(hass, entry).alert_windows(ALERT_AIRING) == []


async def test_alert_windows_before_the_first_evaluation(
    hass: HomeAssistant, area_id: str
) -> None:
    entry = room_entry(area_id)
    entry.add_to_hass(hass)
    coordinator = WindowAiringCoordinator(hass, entry)

    assert coordinator.data is None
    assert coordinator.alert_windows(ALERT_AIRING) == []
    assert coordinator.alert_windows(ALERT_RAIN) == []
    await coordinator.async_shutdown()
