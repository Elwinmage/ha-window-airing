"""What a room measures: temperatures, delta, trend, rain, window counts."""
from __future__ import annotations

import pytest
from homeassistant.core import HomeAssistant

from custom_components.window_airing.const import (
    CONF_EXTERIOR_TEMP,
    CONF_OVERRIDE_INDOOR,
    CONF_RAIN_MM_THRESHOLD,
    CONF_RAIN_SENSOR,
    CONF_WEATHER,
    CONF_WEATHER_RAIN_STATES,
    TREND_MIN_SAMPLES,
)

from .helpers import (
    CLIMATE,
    DOOR,
    INDOOR,
    OUTDOOR,
    RAIN,
    WEATHER,
    WINDOW,
    add_entity,
    coordinator_of,
    elapse,
    furnish,
    refresh,
    settle,
    setup_room,
)

RAIN_RATE = "sensor.rain_rate"


# ── temperatures ─────────────────────────────────────────────────────────────
async def test_delta_between_indoor_and_outdoor(hass: HomeAssistant, area_id: str) -> None:
    furnish(hass, area_id, indoor="24.36")
    entry = await setup_room(hass, area_id)

    data = coordinator_of(hass, entry).data
    assert data["indoor"] == 24.36
    assert data["outdoor"] == 20.0
    assert data["delta"] == 4.36


async def test_indoor_is_the_average_of_the_readable_probes(
    hass: HomeAssistant, area_id: str
) -> None:
    furnish(hass, area_id, indoor="24.0")
    add_entity(hass, "sensor.probe_2", "25.0", area_id=area_id, device_class="temperature")
    add_entity(hass, "sensor.probe_3", "unavailable", area_id=area_id, device_class="temperature")
    add_entity(hass, "sensor.probe_4", "unknown", area_id=area_id, device_class="temperature")
    add_entity(hass, "sensor.probe_5", "n/a", area_id=area_id, device_class="temperature")
    # Registered, but its integration has not given it a state.
    add_entity(hass, "sensor.probe_6", None, area_id=area_id, device_class="temperature")

    entry = await setup_room(hass, area_id)

    assert len(coordinator_of(hass, entry).indoor_sensors) == 6
    assert coordinator_of(hass, entry).data["indoor"] == 24.5


async def test_no_delta_without_indoor(hass: HomeAssistant, area_id: str) -> None:
    furnish(hass, area_id, indoor="unavailable")
    entry = await setup_room(hass, area_id)

    data = coordinator_of(hass, entry).data
    assert data["indoor"] is None
    assert data["delta"] is None


async def test_climate_without_a_temperature_is_ignored(
    hass: HomeAssistant, area_id: str
) -> None:
    furnish(hass, area_id)
    hass.states.async_set(CLIMATE, "off", {})
    entry = await setup_room(hass, area_id, options={CONF_OVERRIDE_INDOOR: CLIMATE})

    assert coordinator_of(hass, entry).data["indoor"] is None


@pytest.mark.parametrize("state", ["unavailable", "unknown", "n/a", None])
async def test_no_delta_without_outdoor(
    hass: HomeAssistant, area_id: str, state: str | None
) -> None:
    furnish(hass, area_id)
    if state is None:
        hass.states.async_remove(OUTDOOR)
    else:
        hass.states.async_set(OUTDOOR, state)
    entry = await setup_room(hass, area_id)

    data = coordinator_of(hass, entry).data
    assert data["outdoor"] is None
    assert data["delta"] is None


async def test_outdoor_from_a_weather_entity(hass: HomeAssistant, area_id: str) -> None:
    furnish(hass, area_id, indoor="24.0")
    hass.states.async_set(WEATHER, "sunny", {"temperature": 18.5})
    entry = await setup_room(hass, area_id, data={CONF_EXTERIOR_TEMP: WEATHER})

    data = coordinator_of(hass, entry).data
    assert data["outdoor"] == 18.5
    assert data["delta"] == 5.5

    # A weather entity that gives no temperature is no source.
    hass.states.async_set(WEATHER, "sunny", {})
    assert (await refresh(hass, entry))["outdoor"] is None


@pytest.mark.parametrize(
    ("entity_id", "state", "key", "expected"),
    [
        (OUTDOOR, "23.5", "delta", 0.5),
        (INDOOR, "21.0", "delta", 1.0),
        (WINDOW, "on", "open_count", 1),
        (RAIN, "on", "raining", True),
        (WEATHER, "pouring", "raining", True),
    ],
)
async def test_a_state_change_refreshes_the_room(
    hass: HomeAssistant, area_id: str, freezer, entity_id: str, state: str, key: str, expected
) -> None:
    furnish(hass, area_id, indoor="24.0")
    hass.states.async_set(RAIN, "off")
    hass.states.async_set(WEATHER, "sunny")
    entry = await setup_room(
        hass, area_id, data={CONF_RAIN_SENSOR: RAIN}, options={CONF_WEATHER: WEATHER}
    )
    await settle(hass, freezer)

    hass.states.async_set(entity_id, state, hass.states.get(entity_id).attributes)
    await hass.async_block_till_done()

    assert coordinator_of(hass, entry).data[key] == expected


async def test_a_burst_of_changes_is_caught_up_after_the_cooldown(
    hass: HomeAssistant, area_id: str, freezer
) -> None:
    furnish(hass, area_id, indoor="24.0")
    entry = await setup_room(hass, area_id)
    await settle(hass, freezer)

    hass.states.async_set(OUTDOOR, "23.0")
    await hass.async_block_till_done()
    hass.states.async_set(OUTDOOR, "22.0")
    await hass.async_block_till_done()
    # Refreshes are debounced: the second change waits for the cooldown.
    assert coordinator_of(hass, entry).data["delta"] == 1.0

    await elapse(hass, freezer, 11)
    assert coordinator_of(hass, entry).data["delta"] == 2.0


async def test_heartbeat_refreshes_the_room(hass: HomeAssistant, area_id: str, freezer) -> None:
    furnish(hass, area_id, indoor="24.0")
    entry = await setup_room(hass, area_id)
    coordinator = coordinator_of(hass, entry)
    samples = len(coordinator._trend)

    await elapse(hass, freezer, 61)

    assert len(coordinator._trend) > samples


# ── trend ────────────────────────────────────────────────────────────────────
async def _warm_up(hass: HomeAssistant, entry, freezer, temperatures: list[float]) -> dict:
    """Feed one indoor reading per minute and return the last evaluation."""
    data: dict = {}
    for temperature in temperatures:
        hass.states.async_set(INDOOR, str(temperature), {"device_class": "temperature"})
        # Only the clock moves: no timer fires, so each reading is one sample.
        freezer.tick(60)
        data = await refresh(hass, entry)
    return data


async def test_trend_needs_enough_samples(hass: HomeAssistant, area_id: str, freezer) -> None:
    furnish(hass, area_id)
    entry = await setup_room(hass, area_id)
    coordinator = coordinator_of(hass, entry)
    coordinator._trend.clear()

    data = await _warm_up(hass, entry, freezer, [24.0, 24.5])

    assert len(coordinator._trend) < TREND_MIN_SAMPLES
    assert data["trend_rising"] is False


async def test_trend_rising(hass: HomeAssistant, area_id: str, freezer) -> None:
    furnish(hass, area_id)
    entry = await setup_room(hass, area_id)

    data = await _warm_up(hass, entry, freezer, [24.0, 24.2, 24.4, 24.6, 24.8, 25.0])

    assert data["trend_rising"] is True


async def test_trend_flat_or_falling(hass: HomeAssistant, area_id: str, freezer) -> None:
    furnish(hass, area_id)
    entry = await setup_room(hass, area_id)

    data = await _warm_up(hass, entry, freezer, [24.0, 24.0, 23.9, 23.9, 23.8, 23.8])

    assert data["trend_rising"] is False


async def test_a_slow_rise_is_not_a_trend(hass: HomeAssistant, area_id: str, freezer) -> None:
    furnish(hass, area_id)
    entry = await setup_room(hass, area_id)

    # 0.01 °C a minute: well under the slope that counts as rising.
    data = await _warm_up(hass, entry, freezer, [24.0, 24.01, 24.02, 24.03, 24.04, 24.05])

    assert data["trend_rising"] is False


async def test_trend_forgets_old_samples(hass: HomeAssistant, area_id: str, freezer) -> None:
    furnish(hass, area_id)
    entry = await setup_room(hass, area_id)
    coordinator = coordinator_of(hass, entry)
    await _warm_up(hass, entry, freezer, [24.0, 24.2, 24.4, 24.6, 24.8, 25.0])
    assert coordinator.data["trend_rising"] is True

    freezer.tick(3600)
    await refresh(hass, entry)

    assert len(coordinator._trend) == 1
    assert coordinator.data["trend_rising"] is False


@pytest.mark.usefixtures("freezer")  # the clock does not move during the test
async def test_trend_needs_time_to_pass(hass: HomeAssistant, area_id: str) -> None:
    furnish(hass, area_id)
    entry = await setup_room(hass, area_id)
    coordinator = coordinator_of(hass, entry)

    # Several readings at the very same instant give no slope.
    for temperature in (24.0, 24.5, 25.0, 25.5, 26.0):
        hass.states.async_set(INDOOR, str(temperature), {"device_class": "temperature"})
        await refresh(hass, entry)

    assert len(coordinator._trend) >= TREND_MIN_SAMPLES
    assert coordinator.data["trend_rising"] is False


async def test_trend_skips_missing_readings(hass: HomeAssistant, area_id: str) -> None:
    furnish(hass, area_id, indoor="unavailable")
    entry = await setup_room(hass, area_id)

    assert len(coordinator_of(hass, entry)._trend) == 0


# ── rain ─────────────────────────────────────────────────────────────────────
async def test_no_rain_without_a_source(hass: HomeAssistant, area_id: str) -> None:
    furnish(hass, area_id)
    entry = await setup_room(hass, area_id)

    assert coordinator_of(hass, entry).data["raining"] is False


async def test_rain_from_a_binary_sensor(hass: HomeAssistant, area_id: str) -> None:
    furnish(hass, area_id)
    hass.states.async_set(RAIN, "off")
    entry = await setup_room(hass, area_id, data={CONF_RAIN_SENSOR: RAIN})
    assert coordinator_of(hass, entry).data["raining"] is False

    hass.states.async_set(RAIN, "on")
    assert (await refresh(hass, entry))["raining"] is True


async def test_rain_sensor_without_a_state(hass: HomeAssistant, area_id: str) -> None:
    furnish(hass, area_id)
    entry = await setup_room(hass, area_id, data={CONF_RAIN_SENSOR: RAIN})

    assert coordinator_of(hass, entry).data["raining"] is False


@pytest.mark.parametrize(
    ("value", "threshold", "raining"),
    [
        ("0.4", None, True),
        ("0", None, False),
        ("0.4", 1.0, False),
        ("1.2", 1.0, True),
        ("unknown", None, False),
    ],
)
async def test_rain_from_a_numeric_sensor(
    hass: HomeAssistant, area_id: str, value: str, threshold: float | None, raining: bool
) -> None:
    furnish(hass, area_id)
    hass.states.async_set(RAIN_RATE, value)
    options = {} if threshold is None else {CONF_RAIN_MM_THRESHOLD: threshold}
    entry = await setup_room(
        hass, area_id, data={CONF_RAIN_SENSOR: RAIN_RATE}, options=options
    )

    assert coordinator_of(hass, entry).data["raining"] is raining


async def test_rain_from_the_weather(hass: HomeAssistant, area_id: str) -> None:
    furnish(hass, area_id)
    hass.states.async_set(WEATHER, "sunny")
    entry = await setup_room(hass, area_id, options={CONF_WEATHER: WEATHER})
    assert coordinator_of(hass, entry).data["raining"] is False

    hass.states.async_set(WEATHER, "pouring")
    assert (await refresh(hass, entry))["raining"] is True


async def test_weather_rain_states_are_configurable(hass: HomeAssistant, area_id: str) -> None:
    furnish(hass, area_id)
    hass.states.async_set(WEATHER, "snowy")
    entry = await setup_room(
        hass,
        area_id,
        options={CONF_WEATHER: WEATHER, CONF_WEATHER_RAIN_STATES: ["snowy"]},
    )

    assert coordinator_of(hass, entry).data["raining"] is True


async def test_weather_backs_a_dry_rain_sensor(hass: HomeAssistant, area_id: str) -> None:
    furnish(hass, area_id)
    hass.states.async_set(RAIN, "off")
    hass.states.async_set(WEATHER, "rainy")
    entry = await setup_room(
        hass, area_id, data={CONF_RAIN_SENSOR: RAIN}, options={CONF_WEATHER: WEATHER}
    )

    assert coordinator_of(hass, entry).data["raining"] is True


async def test_weather_without_a_state(hass: HomeAssistant, area_id: str) -> None:
    furnish(hass, area_id)
    entry = await setup_room(hass, area_id, options={CONF_WEATHER: WEATHER})

    assert coordinator_of(hass, entry).data["raining"] is False


# ── windows ──────────────────────────────────────────────────────────────────
async def test_window_counts(hass: HomeAssistant, area_id: str) -> None:
    furnish(hass, area_id)
    add_entity(
        hass, DOOR, "on", area_id=area_id, device_class="door",
        attributes={"friendly_name": "Garden door"},
    )
    add_entity(hass, "binary_sensor.dead", "unavailable", area_id=area_id, device_class="window")
    add_entity(hass, "binary_sensor.silent", None, area_id=area_id, device_class="window")

    entry = await setup_room(hass, area_id)

    data = coordinator_of(hass, entry).data
    assert data["open_count"] == 1
    assert data["windows_open"] == 1
    # Only the contacts that answer are counted.
    assert data["windows_total"] == 2
    assert data["open_ids"] == [DOOR]
    assert data["open_names"] == ["Garden door"]


async def test_name_of_a_window_without_a_state(hass: HomeAssistant, area_id: str) -> None:
    furnish(hass, area_id)
    coordinator = coordinator_of(hass, await setup_room(hass, area_id))

    assert coordinator._names_of(["binary_sensor.gone", WINDOW]) == [
        "binary_sensor.gone",
        "living room window",
    ]
