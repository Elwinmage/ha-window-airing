"""Helpers shared by the tests: registry entries, config entries, refreshes."""
from __future__ import annotations

from datetime import timedelta
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_fire_time_changed,
)

from custom_components.window_airing.const import (
    CONF_AREA,
    CONF_ENTRY_TYPE,
    CONF_EXTERIOR_TEMP,
    CONF_HEATING_CLIMATES,
    DATA_HOUSE,
    DOMAIN,
    ENTRY_HOUSE,
    HOUSE_UNIQUE_ID,
)

# Entities of the reference room, as other integrations would provide them.
OUTDOOR = "sensor.outdoor_temperature"
WINDOW = "binary_sensor.living_room_window"
DOOR = "binary_sensor.living_room_door"
INDOOR = "sensor.living_room_temperature"
CLIMATE = "climate.living_room"
RAIN = "binary_sensor.rain"
WEATHER = "weather.home"

# What a running AC looks like before the integration turns it off.
AC_ATTRS = {
    "hvac_modes": ["off", "cool", "heat"],
    "current_temperature": 24.0,
    "temperature": 22.0,
    "fan_mode": "auto",
}


def make_area(hass: HomeAssistant, name: str = "Living room") -> str:
    """Create an area and return its id."""
    return ar.async_get(hass).async_create(name).id


def add_entity(
    hass: HomeAssistant,
    entity_id: str,
    state: str | None = None,
    *,
    area_id: str | None = None,
    platform: str = "shelly",
    device_class: str | None = None,
    device_id: str | None = None,
    attributes: dict[str, Any] | None = None,
) -> str:
    """Register an entity as its integration would, and give it a state.

    The device class goes to the registry and to the state attributes, like a
    real entity. Pass `state=None` to leave the entity without a state.
    """
    domain, object_id = entity_id.split(".")
    registry = er.async_get(hass)
    entry = registry.async_get_or_create(
        domain,
        platform,
        object_id,
        suggested_object_id=object_id,
        original_device_class=device_class,
        device_id=device_id,
    )
    assert entry.entity_id == entity_id
    if area_id is not None:
        registry.async_update_entity(entity_id, area_id=area_id)
    if state is not None:
        attrs = dict(attributes or {})
        if device_class is not None:
            attrs.setdefault("device_class", device_class)
        hass.states.async_set(entity_id, state, attrs)
    return entity_id


def furnish(hass: HomeAssistant, area_id: str, *, indoor: str = "24.0") -> None:
    """Put a window contact, a temperature probe and an outdoor probe in place."""
    add_entity(hass, WINDOW, "off", area_id=area_id, device_class="window")
    add_entity(hass, INDOOR, indoor, area_id=area_id, device_class="temperature")
    add_entity(hass, OUTDOOR, "20.0", device_class="temperature")


def room_entry(
    area_id: str,
    *,
    data: dict[str, Any] | None = None,
    options: dict[str, Any] | None = None,
    title: str = "Living room",
) -> MockConfigEntry:
    """A room entry, not added to Home Assistant yet."""
    return MockConfigEntry(
        domain=DOMAIN,
        title=title,
        unique_id=area_id,
        data={CONF_AREA: area_id, CONF_EXTERIOR_TEMP: OUTDOOR, **(data or {})},
        options=options or {},
    )


def house_entry(
    *,
    climates: list[str] | None = None,
    options: dict[str, Any] | None = None,
) -> MockConfigEntry:
    """The home-wide entry, not added to Home Assistant yet."""
    return MockConfigEntry(
        domain=DOMAIN,
        title="House",
        unique_id=HOUSE_UNIQUE_ID,
        data={CONF_ENTRY_TYPE: ENTRY_HOUSE, CONF_HEATING_CLIMATES: climates or []},
        options=options or {},
    )


async def setup_entry(hass: HomeAssistant, entry: MockConfigEntry) -> MockConfigEntry:
    """Add an entry and load it."""
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


async def setup_room(hass: HomeAssistant, area_id: str, **kwargs: Any) -> MockConfigEntry:
    """Add and load a room entry."""
    return await setup_entry(hass, room_entry(area_id, **kwargs))


async def setup_house(hass: HomeAssistant, **kwargs: Any) -> MockConfigEntry:
    """Add and load the home-wide entry."""
    return await setup_entry(hass, house_entry(**kwargs))


def coordinator_of(hass: HomeAssistant, entry: MockConfigEntry):
    """The coordinator (room or house) of a loaded entry."""
    return hass.data[DOMAIN][entry.entry_id]


def house_of(hass: HomeAssistant):
    """The loaded house coordinator."""
    return hass.data[DOMAIN][DATA_HOUSE]


async def refresh(hass: HomeAssistant, entry: MockConfigEntry) -> dict:
    """Evaluate the entry now, without waiting for its debounced refresh."""
    coordinator = coordinator_of(hass, entry)
    await coordinator.async_refresh()
    await hass.async_block_till_done()
    return coordinator.data


async def elapse(hass: HomeAssistant, freezer, seconds: float) -> None:
    """Let time pass, timers included."""
    freezer.tick(timedelta(seconds=seconds))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()


async def settle(hass: HomeAssistant, freezer) -> None:
    """Let the debounced refreshes run out, so the next request runs at once.

    Stays under a minute, so no heartbeat fires either.
    """
    await elapse(hass, freezer, 11)
    await elapse(hass, freezer, 11)


async def set_winter(hass: HomeAssistant, winter: bool = True) -> None:
    """Switch the season by hand and let the rooms follow."""
    await house_of(hass).async_set_winter(winter)
    await hass.async_block_till_done()


def entity_id_of(hass: HomeAssistant, domain: str, entry: MockConfigEntry, key: str) -> str:
    """Entity id of one of the integration's entities, found by its unique id."""
    entity_id = er.async_get(hass).async_get_entity_id(
        domain, DOMAIN, f"{entry.entry_id}_{key}"
    )
    assert entity_id is not None, f"no {domain} entity for {key}"
    return entity_id
