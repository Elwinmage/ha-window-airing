"""Loading, reloading, unloading and removing the entries."""
from __future__ import annotations

from unittest.mock import patch

from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er

from custom_components.window_airing import async_unload_entry
from custom_components.window_airing.const import (
    CONF_THRESHOLD,
    DATA_HOUSE,
    DOMAIN,
)
from custom_components.window_airing.coordinator import WindowAiringCoordinator
from custom_components.window_airing.house import WindowAiringHouse

from .helpers import (
    coordinator_of,
    furnish,
    house_of,
    setup_house,
    setup_room,
)


async def test_room_setup_creates_its_entities(hass: HomeAssistant, area_id: str) -> None:
    furnish(hass, area_id)
    entry = await setup_room(hass, area_id)

    assert entry.state is ConfigEntryState.LOADED
    assert isinstance(coordinator_of(hass, entry), WindowAiringCoordinator)
    entities = er.async_entries_for_config_entry(er.async_get(hass), entry.entry_id)
    assert sorted(e.unique_id.removeprefix(f"{entry.entry_id}_") for e in entities) == [
        "airing_recommended",
        "delta",
        "indoor",
        "notify_delay",
        "open_in_rain",
        "sources",
        "trend_rising",
    ]


async def test_house_setup_creates_its_entities(hass: HomeAssistant) -> None:
    entry = await setup_house(hass)

    assert entry.state is ConfigEntryState.LOADED
    assert isinstance(coordinator_of(hass, entry), WindowAiringHouse)
    # Published for the rooms under a key of its own.
    assert house_of(hass) is coordinator_of(hass, entry)
    entities = er.async_entries_for_config_entry(er.async_get(hass), entry.entry_id)
    assert sorted(e.unique_id.removeprefix(f"{entry.entry_id}_") for e in entities) == [
        "heating_today",
        "sources",
        "winter_max_open",
        "winter_mode",
    ]


async def test_unload_room(hass: HomeAssistant, area_id: str) -> None:
    furnish(hass, area_id)
    entry = await setup_room(hass, area_id)
    coordinator = coordinator_of(hass, entry)

    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()

    assert entry.state is ConfigEntryState.NOT_LOADED
    assert entry.entry_id not in hass.data[DOMAIN]
    # Every subscription is released.
    assert coordinator._unsub_state is None
    assert coordinator._unsub_registry is None
    assert coordinator._unsub_devices is None
    assert coordinator._unsub_interval is None
    assert coordinator._unsub_season is None


async def test_a_failed_unload_keeps_the_room_running(
    hass: HomeAssistant, area_id: str
) -> None:
    furnish(hass, area_id)
    entry = await setup_room(hass, area_id)
    coordinator = coordinator_of(hass, entry)

    with patch.object(hass.config_entries, "async_unload_platforms", return_value=False):
        assert await async_unload_entry(hass, entry) is False

    # Its platforms are still there: so are the coordinator and its listeners.
    assert coordinator_of(hass, entry) is coordinator
    assert coordinator._unsub_state is not None


async def test_unload_house_withdraws_the_season(hass: HomeAssistant, area_id: str) -> None:
    furnish(hass, area_id)
    room = await setup_room(hass, area_id)
    house = await setup_house(hass, climates=["climate.heater"])
    assert coordinator_of(hass, house)._unsub_state is not None

    assert await hass.config_entries.async_unload(house.entry_id)
    await hass.async_block_till_done()

    assert DATA_HOUSE not in hass.data[DOMAIN]
    assert house.entry_id not in hass.data[DOMAIN]
    # The room is still there.
    assert room.entry_id in hass.data[DOMAIN]


async def test_options_update_reloads_the_room(hass: HomeAssistant, area_id: str) -> None:
    furnish(hass, area_id)
    entry = await setup_room(hass, area_id)
    before = coordinator_of(hass, entry)

    hass.config_entries.async_update_entry(entry, options={CONF_THRESHOLD: 1.5})
    await hass.async_block_till_done()

    after = coordinator_of(hass, entry)
    assert after is not before
    assert after._opt(CONF_THRESHOLD, None) == 1.5


async def test_options_update_reloads_the_house(hass: HomeAssistant) -> None:
    entry = await setup_house(hass)
    before = house_of(hass)

    hass.config_entries.async_update_entry(entry, options={"summer_idle_days": 3})
    await hass.async_block_till_done()

    assert house_of(hass) is not before
    assert house_of(hass).summer_idle_days == 3


async def test_remove_entry_deletes_its_store(
    hass: HomeAssistant, area_id: str, hass_storage: dict
) -> None:
    furnish(hass, area_id)
    entry = await setup_room(hass, area_id)
    key = f"{DOMAIN}_{entry.entry_id}"
    await coordinator_of(hass, entry)._persist()
    assert key in hass_storage

    assert await hass.config_entries.async_remove(entry.entry_id)
    await hass.async_block_till_done()

    assert key not in hass_storage
