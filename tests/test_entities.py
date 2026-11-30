"""The entities: what they show, and what the numbers and the switch drive."""
from __future__ import annotations

from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er

from custom_components.window_airing.const import (
    CONF_RAIN_SENSOR,
    DOMAIN,
    REASON_MAX_DURATION,
    SOURCE_MANUAL,
)

from .helpers import (
    DOOR,
    INDOOR,
    OUTDOOR,
    RAIN,
    WINDOW,
    add_entity,
    coordinator_of,
    entity_id_of,
    furnish,
    house_of,
    refresh,
    set_winter,
    setup_house,
    setup_room,
)

HEATER = "climate.heater"


async def _room(hass: HomeAssistant, area_id: str, *, indoor: str = "24.0"):
    furnish(hass, area_id, indoor=indoor)
    add_entity(hass, DOOR, "off", area_id=area_id, device_class="door")
    hass.states.async_set(RAIN, "off")
    return await setup_room(hass, area_id, data={CONF_RAIN_SENSOR: RAIN})


async def _open(hass: HomeAssistant, entry, freezer, entity_id: str, seconds: int) -> None:
    hass.states.async_set(entity_id, "on", hass.states.get(entity_id).attributes)
    await refresh(hass, entry)
    freezer.tick(seconds)
    await refresh(hass, entry)


def _device_of(hass: HomeAssistant, entity_id: str) -> dr.DeviceEntry:
    """The device an entity belongs to."""
    device_id = er.async_get(hass).async_get(entity_id).device_id
    return dr.async_get(hass).async_get(device_id)


async def _set_number(hass: HomeAssistant, entity_id: str, value: float) -> None:
    await hass.services.async_call(
        "number", "set_value", {"entity_id": entity_id, "value": value}, blocking=True
    )
    await hass.async_block_till_done()


# ── room ─────────────────────────────────────────────────────────────────────
async def test_room_device(hass: HomeAssistant, area_id: str) -> None:
    entry = await _room(hass, area_id)

    device = _device_of(hass, entity_id_of(hass, "sensor", entry, "delta"))
    assert device.identifiers == {(DOMAIN, entry.entry_id)}
    assert device.name == "Living room"
    assert device.manufacturer == "Window Airing"
    # Kept out of the room it watches, or its own temperatures would be discovered.
    assert device.area_id is None
    # One device for the whole room.
    entities = er.async_entries_for_device(er.async_get(hass), device.id)
    assert len(entities) == 7


async def test_delta_sensor_at_rest(hass: HomeAssistant, area_id: str) -> None:
    entry = await _room(hass, area_id)

    state = hass.states.get(entity_id_of(hass, "sensor", entry, "delta"))
    assert state.state == "4.0"
    assert state.attributes["unit_of_measurement"] == "°C"
    assert {
        key: state.attributes[key]
        for key in (
            "wa_room",
            "area_id",
            "area_name",
            "windows_open",
            "windows_total",
            "indoor",
            "outdoor",
            "raining",
            "airing",
            "reasons",
            "winter",
            "airing_windows",
            "rain_windows",
        )
    } == {
        "wa_room": True,
        "area_id": area_id,
        "area_name": "Living room",
        "windows_open": 0,
        "windows_total": 2,
        "indoor": 24.0,
        "outdoor": 20.0,
        "raining": False,
        "airing": False,
        "reasons": [],
        "winter": False,
        "airing_windows": [],
        "rain_windows": [],
    }


async def test_delta_sensor_without_a_delta(hass: HomeAssistant, area_id: str) -> None:
    furnish(hass, area_id)
    hass.states.async_set(OUTDOOR, "unavailable")
    entry = await setup_room(hass, area_id)

    assert hass.states.get(entity_id_of(hass, "sensor", entry, "delta")).state == "unknown"


async def test_airing_alert_names_its_windows(
    hass: HomeAssistant, area_id: str, freezer
) -> None:
    entry = await _room(hass, area_id, indoor="20.1")
    binary = entity_id_of(hass, "binary_sensor", entry, "airing_recommended")
    assert hass.states.get(binary).state == "off"
    assert hass.states.get(binary).attributes["windows"] == []

    await _open(hass, entry, freezer, WINDOW, 301)

    state = hass.states.get(binary)
    assert state.state == "on"
    assert state.attributes["reasons"] == ["delta_low"]
    assert state.attributes["windows"] == [WINDOW]
    room = hass.states.get(entity_id_of(hass, "sensor", entry, "delta"))
    assert room.attributes["airing"] is True
    assert room.attributes["reasons"] == ["delta_low"]
    assert room.attributes["airing_windows"] == [WINDOW]
    assert room.attributes["windows_open"] == 1

    # Closed: the alert and its windows go away.
    hass.states.async_set(WINDOW, "off", {"device_class": "window"})
    await refresh(hass, entry)
    assert hass.states.get(binary).state == "off"
    assert hass.states.get(binary).attributes["windows"] == []


async def test_winter_alert_names_the_overdue_windows_only(
    hass: HomeAssistant, area_id: str, freezer
) -> None:
    await setup_house(hass)
    entry = await _room(hass, area_id)
    await set_winter(hass)
    await _open(hass, entry, freezer, WINDOW, 500)
    await _open(hass, entry, freezer, DOOR, 101)

    state = hass.states.get(entity_id_of(hass, "binary_sensor", entry, "airing_recommended"))
    assert state.state == "on"
    assert state.attributes["reasons"] == [REASON_MAX_DURATION]
    assert state.attributes["windows"] == [WINDOW]
    room = hass.states.get(entity_id_of(hass, "sensor", entry, "delta"))
    assert room.attributes["winter"] is True
    assert room.attributes["windows_open"] == 2
    assert room.attributes["airing_windows"] == [WINDOW]


async def test_open_in_rain_names_its_windows(hass: HomeAssistant, area_id: str) -> None:
    entry = await _room(hass, area_id)
    binary = entity_id_of(hass, "binary_sensor", entry, "open_in_rain")
    assert hass.states.get(binary).state == "off"
    assert hass.states.get(binary).attributes["device_class"] == "problem"

    # Raining with everything closed is no problem.
    hass.states.async_set(RAIN, "on")
    await refresh(hass, entry)
    assert hass.states.get(binary).state == "off"
    assert hass.states.get(binary).attributes["windows"] == []

    hass.states.async_set(DOOR, "on", {"device_class": "door"})
    await refresh(hass, entry)

    state = hass.states.get(binary)
    assert state.state == "on"
    assert state.attributes["windows"] == [DOOR]
    room = hass.states.get(entity_id_of(hass, "sensor", entry, "delta"))
    assert room.attributes["raining"] is True
    assert room.attributes["rain_windows"] == [DOOR]
    assert room.attributes["airing_windows"] == []


async def test_indoor_sensor(hass: HomeAssistant, area_id: str) -> None:
    entry = await _room(hass, area_id)

    state = hass.states.get(entity_id_of(hass, "sensor", entry, "indoor"))
    assert state.state == "24.0"
    assert state.attributes["sensors"] == [INDOOR]


async def test_sources_sensor(hass: HomeAssistant, area_id: str) -> None:
    entry = await _room(hass, area_id)

    state = hass.states.get(entity_id_of(hass, "sensor", entry, "sources"))
    # Two contacts, the indoor probe, the outdoor probe and the rain sensor.
    assert state.state == "5"
    assert state.attributes["area_id"] == area_id
    assert state.attributes["windows"] == [WINDOW, DOOR]
    assert state.attributes["windows_source"] == "auto"
    assert state.attributes["indoor_sensors"] == [INDOOR]
    assert state.attributes["exterior_temp"] == OUTDOOR
    assert state.attributes["rain_sensor"] == RAIN
    assert state.attributes["weather"] is None
    assert state.attributes["excluded"] == []


async def test_trend_sensor(hass: HomeAssistant, area_id: str, freezer) -> None:
    entry = await _room(hass, area_id)
    binary = entity_id_of(hass, "binary_sensor", entry, "trend_rising")
    assert hass.states.get(binary).state == "off"

    for temperature in (24.2, 24.4, 24.6, 24.8, 25.0, 25.2):
        hass.states.async_set(INDOOR, str(temperature), {"device_class": "temperature"})
        freezer.tick(60)
        await refresh(hass, entry)

    assert hass.states.get(binary).state == "on"


async def test_notify_delay_number(hass: HomeAssistant, area_id: str, freezer, alerts: list) -> None:
    entry = await _room(hass, area_id, indoor="20.1")
    number = entity_id_of(hass, "number", entry, "notify_delay")
    assert hass.states.get(number).state == "5.0"
    assert coordinator_of(hass, entry).notify_delay_s == 300

    await _set_number(hass, number, 1)

    assert hass.states.get(number).state == "1.0"
    assert coordinator_of(hass, entry).notify_delay_s == 60
    # The alert now comes after one minute.
    await _open(hass, entry, freezer, WINDOW, 61)
    assert len(alerts) == 1


async def test_notify_delay_is_restored(hass: HomeAssistant, area_id: str) -> None:
    entry = await _room(hass, area_id)
    number = entity_id_of(hass, "number", entry, "notify_delay")
    await _set_number(hass, number, 12)

    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()

    assert hass.states.get(number).state == "12.0"
    assert coordinator_of(hass, entry).notify_delay_s == 720


# ── house ────────────────────────────────────────────────────────────────────
async def test_house_device(hass: HomeAssistant) -> None:
    entry = await setup_house(hass)

    device = _device_of(hass, entity_id_of(hass, "switch", entry, "winter_mode"))
    assert device.identifiers == {(DOMAIN, entry.entry_id)}
    assert device.name == "House"
    assert device.model == "Season manager"
    entities = er.async_entries_for_device(er.async_get(hass), device.id)
    assert len(entities) == 4


async def test_heating_today_sensor(hass: HomeAssistant, freezer) -> None:
    hass.states.async_set(HEATER, "heat", {"hvac_action": "heating"})
    entry = await setup_house(hass, climates=[HEATER])
    sensor = entity_id_of(hass, "sensor", entry, "heating_today")
    assert hass.states.get(sensor).state == "0.0"

    freezer.tick(120)
    await refresh(hass, entry)

    state = hass.states.get(sensor)
    assert state.state == "2.0"
    assert state.attributes["unit_of_measurement"] == "min"
    assert state.attributes["heating_now"] is True
    assert state.attributes["days_without_heating"] == 0


async def test_house_sources_sensor(hass: HomeAssistant) -> None:
    entry = await setup_house(hass, climates=[HEATER, "climate.heater_2"])

    state = hass.states.get(entity_id_of(hass, "sensor", entry, "sources"))
    assert state.state == "2"
    assert state.attributes["climates"] == [HEATER, "climate.heater_2"]


async def test_winter_switch(hass: HomeAssistant, area_id: str) -> None:
    entry = await setup_house(hass)
    room = await _room(hass, area_id)
    switch = entity_id_of(hass, "switch", entry, "winter_mode")
    state = hass.states.get(switch)
    assert state.state == "off"
    assert state.attributes["source"] is None
    assert state.attributes["changed_at"] is None

    await hass.services.async_call("switch", "turn_on", {"entity_id": switch}, blocking=True)
    await hass.async_block_till_done()

    state = hass.states.get(switch)
    assert state.state == "on"
    assert state.attributes["source"] == SOURCE_MANUAL
    assert state.attributes["changed_at"] == house_of(hass).changed_at
    assert house_of(hass).winter is True
    assert (await refresh(hass, room))["winter"] is True

    await hass.services.async_call("switch", "turn_off", {"entity_id": switch}, blocking=True)
    await hass.async_block_till_done()

    assert hass.states.get(switch).state == "off"
    assert house_of(hass).winter is False


async def test_winter_max_open_number(
    hass: HomeAssistant, area_id: str, freezer, alerts: list, season_signals: list
) -> None:
    entry = await setup_house(hass)
    room = await _room(hass, area_id)
    await set_winter(hass)
    number = entity_id_of(hass, "number", entry, "winter_max_open")
    assert hass.states.get(number).state == "10.0"
    assert house_of(hass).winter_max_open_s == 600
    season_signals.clear()

    await _set_number(hass, number, 2)

    # The rooms are told, so they re-evaluate with the new time.
    assert season_signals == [True]
    assert hass.states.get(number).state == "2.0"
    assert house_of(hass).winter_max_open_s == 120
    # Every room now alerts after two minutes.
    await _open(hass, room, freezer, WINDOW, 121)
    assert [e.data["reasons"] for e in alerts] == [[REASON_MAX_DURATION]]


async def test_winter_max_open_is_restored(hass: HomeAssistant) -> None:
    entry = await setup_house(hass)
    number = entity_id_of(hass, "number", entry, "winter_max_open")
    await _set_number(hass, number, 25)

    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()

    assert hass.states.get(number).state == "25.0"
    assert house_of(hass).winter_max_open_s == 1500
