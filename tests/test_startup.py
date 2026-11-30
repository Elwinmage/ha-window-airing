"""Restarts: persisted memory, the boot grace period, the season hand-over."""
from __future__ import annotations

from datetime import timedelta

import pytest
from homeassistant.config_entries import ConfigEntryDisabler, ConfigEntryState
from homeassistant.core import CoreState, HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util

from custom_components.window_airing.const import (
    CONF_MANAGE_CLIM,
    CONF_RAIN_ALERT,
    CONF_RAIN_SENSOR,
    DOMAIN,
    STARTUP_GRACE,
)

from .helpers import (
    AC_ATTRS,
    CLIMATE,
    DOOR,
    RAIN,
    WINDOW,
    add_entity,
    coordinator_of,
    furnish,
    house_entry,
    make_area,
    refresh,
    room_entry,
    setup_entry,
    setup_house,
    setup_room,
)


def _store(hass_storage: dict, entry, data: dict) -> None:
    """What a previous run left on disk for this entry."""
    key = f"{DOMAIN}_{entry.entry_id}"
    hass_storage[key] = {"version": 1, "minor_version": 1, "key": key, "data": data}


# ── persisted memory ─────────────────────────────────────────────────────────
async def test_memory_is_restored(hass: HomeAssistant, area_id: str, hass_storage: dict) -> None:
    furnish(hass, area_id)
    hass.states.async_set(WINDOW, "on", {"device_class": "window"})
    entry = room_entry(area_id)
    opened = dt_util.utcnow() - timedelta(hours=1)
    _store(
        hass_storage,
        entry,
        {
            "airing_sent": True,
            "clim_memorized": True,
            "clim_saved": {CLIMATE: {"hvac_mode": "cool"}},
            "open_since": {WINDOW: opened.isoformat()},
        },
    )

    await setup_entry(hass, entry)
    coordinator = coordinator_of(hass, entry)

    assert coordinator._airing_sent is True
    assert coordinator._clim_memorized is True
    assert coordinator._clim_saved == {CLIMATE: {"hvac_mode": "cool"}}
    assert coordinator._open_since == {WINDOW: opened}


async def test_no_second_rain_alert_after_a_restart(
    hass: HomeAssistant, area_id: str, alerts: list, hass_storage: dict
) -> None:
    furnish(hass, area_id)
    hass.states.async_set(WINDOW, "on", {"device_class": "window"})
    hass.states.async_set(RAIN, "on")
    entry = room_entry(
        area_id, data={CONF_RAIN_SENSOR: RAIN}, options={CONF_RAIN_ALERT: True}
    )
    opened = dt_util.utcnow() - timedelta(hours=1)
    _store(
        hass_storage,
        entry,
        {"rain_sent": True, "open_since": {WINDOW: opened.isoformat()}},
    )

    await setup_entry(hass, entry)

    assert coordinator_of(hass, entry)._rain_sent is True
    assert alerts == []


async def test_winter_reminders_go_on_after_a_restart(
    hass: HomeAssistant, area_id: str, freezer, alerts: list, hass_storage: dict
) -> None:
    furnish(hass, area_id)
    hass.states.async_set(WINDOW, "on", {"device_class": "window"})
    house = house_entry()
    _store(hass_storage, house, {"winter": True, "source": "manual"})
    entry = room_entry(area_id)
    now = dt_util.utcnow()
    _store(
        hass_storage,
        entry,
        {
            "open_since": {WINDOW: (now - timedelta(minutes=30)).isoformat()},
            # First alert and one reminder sent, the last one 5 minutes ago.
            "winter_alerts": {
                WINDOW: {"count": 2, "last": (now - timedelta(minutes=5)).isoformat()}
            },
        },
    )

    await setup_entry(hass, house)
    await setup_entry(hass, entry)
    assert coordinator_of(hass, entry).data["winter"] is True
    assert alerts == []

    freezer.tick(301)
    await refresh(hass, entry)
    assert [e.data["reminder"] for e in alerts] == [2]


async def test_no_second_alert_after_a_restart(
    hass: HomeAssistant, area_id: str, alerts: list, hass_storage: dict
) -> None:
    furnish(hass, area_id, indoor="20.1")
    hass.states.async_set(WINDOW, "on", {"device_class": "window"})
    entry = room_entry(area_id)
    opened = dt_util.utcnow() - timedelta(hours=1)
    _store(
        hass_storage,
        entry,
        {"airing_sent": True, "open_since": {WINDOW: opened.isoformat()}},
    )

    await setup_entry(hass, entry)

    # The alert of this opening was sent before the restart.
    assert coordinator_of(hass, entry).data["airing_reasons"] == ["delta_low"]
    assert alerts == []


async def test_opening_time_survives_a_restart(
    hass: HomeAssistant, area_id: str, alerts: list, hass_storage: dict
) -> None:
    furnish(hass, area_id, indoor="20.1")
    # The contact has just come back: its state is brand new.
    hass.states.async_set(WINDOW, "on", {"device_class": "window"})
    entry = room_entry(area_id)
    opened = dt_util.utcnow() - timedelta(minutes=20)
    _store(hass_storage, entry, {"open_since": {WINDOW: opened.isoformat()}})

    await setup_entry(hass, entry)

    assert coordinator_of(hass, entry).data["open_delayed_notify"] is True
    assert [e.data["window_ids"] for e in alerts] == [[WINDOW]]


async def test_unreadable_opening_time_is_dropped(
    hass: HomeAssistant, area_id: str, hass_storage: dict
) -> None:
    furnish(hass, area_id)
    hass.states.async_set(WINDOW, "on", {"device_class": "window"})
    entry = room_entry(area_id)
    _store(hass_storage, entry, {"open_since": {WINDOW: "yesterday"}, "clim_saved": None})

    await setup_entry(hass, entry)
    coordinator = coordinator_of(hass, entry)

    # Falls back on when the state last changed.
    assert coordinator._open_since == {WINDOW: hass.states.get(WINDOW).last_changed}
    assert coordinator._clim_saved == {}
    assert coordinator._winter_alerts == {}


async def test_opening_time_is_kept_while_the_contact_is_away(
    hass: HomeAssistant, area_id: str, freezer
) -> None:
    furnish(hass, area_id)
    entry = await setup_room(hass, area_id)
    coordinator = coordinator_of(hass, entry)
    hass.states.async_set(WINDOW, "on", {"device_class": "window"})
    await refresh(hass, entry)
    opened = coordinator._open_since[WINDOW]

    freezer.tick(600)
    hass.states.async_set(WINDOW, "unavailable", {"device_class": "window"})
    await refresh(hass, entry)
    assert coordinator._open_since == {WINDOW: opened}

    hass.states.async_remove(WINDOW)
    await refresh(hass, entry)
    assert coordinator._open_since == {WINDOW: opened}

    # Back and still open: the opening time has not moved.
    freezer.tick(600)
    hass.states.async_set(WINDOW, "on", {"device_class": "window"})
    data = await refresh(hass, entry)
    assert coordinator._open_since == {WINDOW: opened}
    assert data["open_delayed_notify"] is True

    hass.states.async_set(WINDOW, "off", {"device_class": "window"})
    await refresh(hass, entry)
    assert coordinator._open_since == {}


async def test_a_window_leaving_the_room_is_forgotten(
    hass: HomeAssistant, area_id: str
) -> None:
    furnish(hass, area_id)
    add_entity(hass, DOOR, "on", area_id=area_id, device_class="door")
    entry = await setup_room(hass, area_id)
    coordinator = coordinator_of(hass, entry)
    assert list(coordinator._open_since) == [DOOR]

    er.async_get(hass).async_update_entity(DOOR, area_id=make_area(hass, "Kitchen"))
    await hass.async_block_till_done()
    await refresh(hass, entry)

    assert coordinator.windows == [WINDOW]
    assert coordinator._open_since == {}


# ── boot grace period ────────────────────────────────────────────────────────
async def _booting_room(hass: HomeAssistant, area_id: str, hass_storage: dict, window: str | None):
    """A room restarted with a cut climate in memory and a contact not back yet."""
    furnish(hass, area_id)
    add_entity(hass, CLIMATE, "off", area_id=area_id, attributes=AC_ATTRS)
    if window is None:
        hass.states.async_remove(WINDOW)
    else:
        hass.states.async_set(WINDOW, window, {"device_class": "window"})
    entry = room_entry(area_id, options={CONF_MANAGE_CLIM: True})
    _store(
        hass_storage,
        entry,
        {"clim_memorized": True, "clim_saved": {CLIMATE: {"hvac_mode": "cool"}}},
    )
    return await setup_entry(hass, entry)


@pytest.mark.parametrize("state", ["unavailable", "unknown", None])
async def test_nothing_is_done_while_contacts_are_unknown(
    hass: HomeAssistant,
    area_id: str,
    climate_calls: dict,
    hass_storage: dict,
    state: str | None,
) -> None:
    entry = await _booting_room(hass, area_id, hass_storage, state)

    # Read as "closed", an unknown contact would restore the climate.
    assert coordinator_of(hass, entry)._clim_memorized is True
    assert climate_calls["set_hvac_mode"] == []


async def test_a_dead_contact_counts_as_closed_after_the_grace(
    hass: HomeAssistant, area_id: str, freezer, climate_calls: dict, hass_storage: dict
) -> None:
    entry = await _booting_room(hass, area_id, hass_storage, "unavailable")

    freezer.tick(STARTUP_GRACE - 10)
    await refresh(hass, entry)
    assert climate_calls["set_hvac_mode"] == []

    freezer.tick(11)
    await refresh(hass, entry)
    assert [c.data for c in climate_calls["set_hvac_mode"]] == [
        {"entity_id": CLIMATE, "hvac_mode": "cool"}
    ]
    assert coordinator_of(hass, entry)._clim_memorized is False


async def test_known_contacts_end_the_wait_at_once(
    hass: HomeAssistant, area_id: str, climate_calls: dict, hass_storage: dict
) -> None:
    entry = await _booting_room(hass, area_id, hass_storage, "off")

    assert len(climate_calls["set_hvac_mode"]) == 1
    assert coordinator_of(hass, entry)._clim_memorized is False


async def test_nothing_is_done_while_home_assistant_is_stopped(
    hass: HomeAssistant, area_id: str, climate_calls: dict, hass_storage: dict
) -> None:
    entry = await _booting_room(hass, area_id, hass_storage, "unavailable")
    hass.states.async_set(WINDOW, "off", {"device_class": "window"})
    hass.set_state(CoreState.not_running)
    try:
        await refresh(hass, entry)
        assert climate_calls["set_hvac_mode"] == []
    finally:
        hass.set_state(CoreState.running)

    await refresh(hass, entry)
    assert len(climate_calls["set_hvac_mode"]) == 1


# ── season hand-over ─────────────────────────────────────────────────────────
async def test_season_is_known_without_a_house(hass: HomeAssistant, area_id: str) -> None:
    furnish(hass, area_id)
    entry = await setup_room(hass, area_id)

    assert coordinator_of(hass, entry)._season_known() is True


async def test_season_is_known_once_the_house_is_loaded(
    hass: HomeAssistant, area_id: str
) -> None:
    furnish(hass, area_id)
    entry = await setup_room(hass, area_id)
    await setup_house(hass)

    assert coordinator_of(hass, entry)._season_known() is True


async def test_rooms_wait_for_a_house_that_is_not_loaded_yet(
    hass: HomeAssistant, area_id: str, freezer, alerts: list
) -> None:
    furnish(hass, area_id, indoor="20.1")
    entry = await setup_room(hass, area_id)
    house = await setup_house(hass)
    assert await hass.config_entries.async_unload(house.entry_id)
    await hass.async_block_till_done()
    coordinator = coordinator_of(hass, entry)
    assert coordinator._season_known() is False

    # Summer rules would alert here: nothing is decided without the season.
    hass.states.async_set(WINDOW, "on", {"device_class": "window"})
    await refresh(hass, entry)
    freezer.tick(301)
    data = await refresh(hass, entry)
    assert data["airing_reasons"] == ["delta_low"]
    assert alerts == []

    assert await hass.config_entries.async_setup(house.entry_id)
    await hass.async_block_till_done()
    await refresh(hass, entry)
    assert len(alerts) == 1


async def test_a_broken_house_does_not_block_the_rooms(
    hass: HomeAssistant, area_id: str
) -> None:
    furnish(hass, area_id)
    entry = await setup_room(hass, area_id)
    coordinator = coordinator_of(hass, entry)
    house = house_entry()
    house.add_to_hass(hass)
    assert coordinator._season_known() is False

    for state in (
        ConfigEntryState.SETUP_ERROR,
        ConfigEntryState.MIGRATION_ERROR,
        ConfigEntryState.FAILED_UNLOAD,
    ):
        house.mock_state(hass, state)
        assert coordinator._season_known() is True
    house.mock_state(hass, ConfigEntryState.NOT_LOADED)


async def test_a_disabled_house_does_not_block_the_rooms(
    hass: HomeAssistant, area_id: str
) -> None:
    furnish(hass, area_id)
    entry = await setup_room(hass, area_id)
    house = await setup_house(hass)

    await hass.config_entries.async_set_disabled_by(
        house.entry_id, ConfigEntryDisabler.USER
    )
    await hass.async_block_till_done()

    assert coordinator_of(hass, entry)._season_known() is True
    assert coordinator_of(hass, entry).winter is False
