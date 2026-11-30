"""Climate control: cut while a window is open, put back as it was on close."""
from __future__ import annotations

import logging

import pytest
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import HomeAssistantError

from custom_components.window_airing.const import (
    CONF_MANAGE_CLIM,
    CONF_OPEN_DELAY,
    CONF_OVERRIDE_CLIM,
    CONF_WINTER_CUT_HEAT_ONLY,
    DOMAIN,
)

from .helpers import (
    AC_ATTRS,
    CLIMATE,
    WINDOW,
    add_entity,
    coordinator_of,
    furnish,
    refresh,
    room_entry,
    set_winter,
    setup_entry,
    setup_house,
    setup_room,
)

RADIATOR = "climate.radiator"
RADIATOR_ATTRS = {"hvac_modes": ["off", "heat"], "temperature": 19.0}


async def _room(hass: HomeAssistant, area_id: str, **options):
    furnish(hass, area_id)
    add_entity(hass, CLIMATE, "cool", area_id=area_id, attributes=AC_ATTRS)
    return await setup_room(hass, area_id, options={CONF_MANAGE_CLIM: True, **options})


async def _open(hass: HomeAssistant, entry, freezer, seconds: int = 61) -> dict:
    hass.states.async_set(WINDOW, "on", hass.states.get(WINDOW).attributes)
    await refresh(hass, entry)
    freezer.tick(seconds)
    return await refresh(hass, entry)


async def _close(hass: HomeAssistant, entry) -> dict:
    hass.states.async_set(WINDOW, "off", hass.states.get(WINDOW).attributes)
    return await refresh(hass, entry)


def _targets(calls: list[ServiceCall]) -> list:
    return [call.data["entity_id"] for call in calls]


async def test_climate_is_left_alone_by_default(
    hass: HomeAssistant, area_id: str, freezer, climate_calls: dict
) -> None:
    furnish(hass, area_id)
    add_entity(hass, CLIMATE, "cool", area_id=area_id, attributes=AC_ATTRS)
    entry = await setup_room(hass, area_id)

    await _open(hass, entry, freezer, seconds=3600)
    await _close(hass, entry)

    assert all(calls == [] for calls in climate_calls.values())


async def test_no_climate_to_manage(
    hass: HomeAssistant, area_id: str, freezer, climate_calls: dict
) -> None:
    furnish(hass, area_id)
    entry = await setup_room(hass, area_id, options={CONF_MANAGE_CLIM: True})

    await _open(hass, entry, freezer)
    await _close(hass, entry)

    assert all(calls == [] for calls in climate_calls.values())
    assert coordinator_of(hass, entry)._clim_memorized is False


async def test_cut_after_the_open_delay(
    hass: HomeAssistant, area_id: str, freezer, climate_calls: dict, hass_storage: dict
) -> None:
    entry = await _room(hass, area_id)
    coordinator = coordinator_of(hass, entry)

    await _open(hass, entry, freezer, seconds=59)
    assert climate_calls["turn_off"] == []

    freezer.tick(2)
    await refresh(hass, entry)

    assert _targets(climate_calls["turn_off"]) == [[CLIMATE]]
    snapshot = {CLIMATE: {"hvac_mode": "cool", "temperature": 22.0, "fan_mode": "auto"}}
    assert coordinator._clim_saved == snapshot
    assert coordinator._clim_memorized is True
    stored = hass_storage[f"{DOMAIN}_{entry.entry_id}"]["data"]
    assert stored["clim_memorized"] is True
    assert stored["clim_saved"] == snapshot

    # Cut once, not at every evaluation.
    freezer.tick(600)
    await refresh(hass, entry)
    assert len(climate_calls["turn_off"]) == 1


async def test_open_delay_is_configurable(
    hass: HomeAssistant, area_id: str, freezer, climate_calls: dict
) -> None:
    entry = await _room(hass, area_id, **{CONF_OPEN_DELAY: 300})

    await _open(hass, entry, freezer, seconds=61)
    assert climate_calls["turn_off"] == []

    freezer.tick(240)
    await refresh(hass, entry)
    assert len(climate_calls["turn_off"]) == 1


async def test_restored_as_it_was_on_close(
    hass: HomeAssistant, area_id: str, freezer, climate_calls: dict
) -> None:
    entry = await _room(hass, area_id)
    coordinator = coordinator_of(hass, entry)
    await _open(hass, entry, freezer)

    await _close(hass, entry)

    assert [c.data for c in climate_calls["set_hvac_mode"]] == [
        {"entity_id": CLIMATE, "hvac_mode": "cool"}
    ]
    assert [c.data for c in climate_calls["set_temperature"]] == [
        {"entity_id": CLIMATE, "temperature": 22.0}
    ]
    assert [c.data for c in climate_calls["set_fan_mode"]] == [
        {"entity_id": CLIMATE, "fan_mode": "auto"}
    ]
    assert climate_calls["set_preset_mode"] == []
    assert climate_calls["set_swing_mode"] == []
    assert climate_calls["turn_on"] == []
    assert coordinator._clim_saved == {}
    assert coordinator._clim_memorized is False

    # Nothing left to restore on the next evaluations.
    await refresh(hass, entry)
    assert len(climate_calls["set_hvac_mode"]) == 1


async def test_every_saved_setting_is_restored(
    hass: HomeAssistant, area_id: str, freezer, climate_calls: dict
) -> None:
    furnish(hass, area_id)
    add_entity(
        hass,
        CLIMATE,
        "heat_cool",
        area_id=area_id,
        attributes={
            "hvac_modes": ["off", "heat_cool"],
            "target_temp_low": 19.0,
            "target_temp_high": 25.0,
            "preset_mode": "eco",
            "swing_mode": "vertical",
        },
    )
    entry = await setup_room(hass, area_id, options={CONF_MANAGE_CLIM: True})
    await _open(hass, entry, freezer)

    await _close(hass, entry)

    assert [c.data for c in climate_calls["set_hvac_mode"]] == [
        {"entity_id": CLIMATE, "hvac_mode": "heat_cool"}
    ]
    assert [c.data for c in climate_calls["set_temperature"]] == [
        {"entity_id": CLIMATE, "target_temp_low": 19.0, "target_temp_high": 25.0}
    ]
    assert [c.data for c in climate_calls["set_preset_mode"]] == [
        {"entity_id": CLIMATE, "preset_mode": "eco"}
    ]
    assert [c.data for c in climate_calls["set_swing_mode"]] == [
        {"entity_id": CLIMATE, "swing_mode": "vertical"}
    ]
    assert climate_calls["set_fan_mode"] == []


async def test_mode_without_a_setpoint(
    hass: HomeAssistant, area_id: str, freezer, climate_calls: dict
) -> None:
    furnish(hass, area_id)
    add_entity(
        hass, CLIMATE, "fan_only", area_id=area_id,
        attributes={"hvac_modes": ["off", "cool", "fan_only"]},
    )
    entry = await setup_room(hass, area_id, options={CONF_MANAGE_CLIM: True})
    await _open(hass, entry, freezer)

    await _close(hass, entry)

    assert [c.data["hvac_mode"] for c in climate_calls["set_hvac_mode"]] == ["fan_only"]
    assert climate_calls["set_temperature"] == []


@pytest.mark.parametrize("state", ["off", "unavailable", "unknown"])
async def test_a_stopped_climate_is_not_touched(
    hass: HomeAssistant, area_id: str, freezer, climate_calls: dict, state: str
) -> None:
    furnish(hass, area_id)
    add_entity(hass, CLIMATE, state, area_id=area_id, attributes=AC_ATTRS)
    entry = await setup_room(hass, area_id, options={CONF_MANAGE_CLIM: True})

    await _open(hass, entry, freezer)
    assert climate_calls["turn_off"] == []
    assert coordinator_of(hass, entry)._clim_memorized is False

    # It was off before the window opened: it stays off after.
    await _close(hass, entry)
    assert all(calls == [] for calls in climate_calls.values())


async def test_only_the_running_climates_are_cut(
    hass: HomeAssistant, area_id: str, freezer, climate_calls: dict
) -> None:
    furnish(hass, area_id)
    add_entity(hass, CLIMATE, "cool", area_id=area_id, attributes=AC_ATTRS)
    add_entity(hass, "climate.bedroom", "off", area_id=area_id, attributes=AC_ATTRS)
    entry = await setup_room(
        hass,
        area_id,
        options={
            CONF_MANAGE_CLIM: True,
            # The last one is listed by hand but has no state.
            CONF_OVERRIDE_CLIM: [CLIMATE, "climate.bedroom", "climate.ghost"],
        },
    )

    await _open(hass, entry, freezer)

    assert _targets(climate_calls["turn_off"]) == [[CLIMATE]]
    assert list(coordinator_of(hass, entry)._clim_saved) == [CLIMATE]


async def test_legacy_memory_without_a_snapshot(
    hass: HomeAssistant, area_id: str, climate_calls: dict, hass_storage: dict
) -> None:
    """A store written before snapshots existed only says "it was on"."""
    furnish(hass, area_id)
    add_entity(hass, CLIMATE, "off", area_id=area_id, attributes=AC_ATTRS)
    entry = room_entry(area_id, options={CONF_MANAGE_CLIM: True})
    hass_storage[f"{DOMAIN}_{entry.entry_id}"] = {
        "version": 1,
        "minor_version": 1,
        "key": f"{DOMAIN}_{entry.entry_id}",
        "data": {"clim_memorized": True},
    }

    await setup_entry(hass, entry)

    assert _targets(climate_calls["turn_on"]) == [[CLIMATE]]
    assert climate_calls["set_hvac_mode"] == []
    assert coordinator_of(hass, entry)._clim_memorized is False


async def test_a_failing_restore_step_does_not_stop_the_others(
    hass: HomeAssistant,
    area_id: str,
    freezer,
    climate_calls: dict,
    caplog: pytest.LogCaptureFixture,
) -> None:
    entry = await _room(hass, area_id)
    await _open(hass, entry, freezer)

    async def refuse(_call: ServiceCall) -> None:
        raise HomeAssistantError("setpoint refused")

    hass.services.async_register("climate", "set_temperature", refuse)

    with caplog.at_level(logging.WARNING):
        await _close(hass, entry)

    assert "climate.set_temperature on climate.living_room failed" in caplog.text
    assert "setpoint refused" in caplog.text
    # The mode before it and the fan after it went through.
    assert len(climate_calls["set_hvac_mode"]) == 1
    assert len(climate_calls["set_fan_mode"]) == 1
    assert coordinator_of(hass, entry)._clim_memorized is False


# ── winter ───────────────────────────────────────────────────────────────────
async def _winter_room(hass: HomeAssistant, area_id: str, **options):
    furnish(hass, area_id)
    add_entity(hass, CLIMATE, "heat", area_id=area_id, attributes=AC_ATTRS)
    add_entity(hass, RADIATOR, "heat", area_id=area_id, attributes=RADIATOR_ATTRS)
    await setup_house(hass)
    entry = await setup_room(hass, area_id, options={CONF_MANAGE_CLIM: True, **options})
    await set_winter(hass)
    return entry


async def test_winter_keeps_heat_only_devices_on(
    hass: HomeAssistant, area_id: str, freezer, climate_calls: dict
) -> None:
    entry = await _winter_room(hass, area_id)

    await _open(hass, entry, freezer)

    # The reversible AC is cut, the radiator keeps heating.
    assert _targets(climate_calls["turn_off"]) == [[CLIMATE]]


async def test_winter_can_cut_heat_only_devices_too(
    hass: HomeAssistant, area_id: str, freezer, climate_calls: dict
) -> None:
    entry = await _winter_room(hass, area_id, **{CONF_WINTER_CUT_HEAT_ONLY: True})

    await _open(hass, entry, freezer)

    assert sorted(climate_calls["turn_off"][0].data["entity_id"]) == sorted(
        [CLIMATE, RADIATOR]
    )


async def test_summer_cuts_every_climate(
    hass: HomeAssistant, area_id: str, freezer, climate_calls: dict
) -> None:
    entry = await _winter_room(hass, area_id)
    await set_winter(hass, False)

    await _open(hass, entry, freezer)

    assert sorted(climate_calls["turn_off"][0].data["entity_id"]) == sorted(
        [CLIMATE, RADIATOR]
    )


async def test_winter_with_radiators_only_cuts_nothing(
    hass: HomeAssistant, area_id: str, freezer, climate_calls: dict
) -> None:
    furnish(hass, area_id)
    add_entity(hass, RADIATOR, "heat", area_id=area_id, attributes=RADIATOR_ATTRS)
    await setup_house(hass)
    entry = await setup_room(hass, area_id, options={CONF_MANAGE_CLIM: True})
    await set_winter(hass)

    await _open(hass, entry, freezer)

    assert climate_calls["turn_off"] == []
    assert coordinator_of(hass, entry)._clim_memorized is False


async def test_a_climate_without_a_state_cannot_cool(
    hass: HomeAssistant, area_id: str
) -> None:
    furnish(hass, area_id)
    coordinator = coordinator_of(hass, await setup_room(hass, area_id))

    assert coordinator._can_cool("climate.ghost") is False
