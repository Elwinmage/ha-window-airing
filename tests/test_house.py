"""The home-wide entry: heating time, manual and automatic season changes."""
from __future__ import annotations

from datetime import date

import pytest
from homeassistant.core import CoreState, HomeAssistant

from custom_components.window_airing.const import (
    ALERT_SEASON,
    CONF_SUMMER_IDLE_DAYS,
    CONF_SUMMER_START_MONTH,
    CONF_WINTER_HEATING_MIN,
    CONF_WINTER_MAX_REMINDERS,
    CONF_WINTER_REMINDER_INTERVAL,
    CONF_WINTER_START_MONTH,
    DOMAIN,
    SOURCE_AUTO,
    SOURCE_MANUAL,
)
from custom_components.window_airing.house import month_in_range

from .helpers import (
    coordinator_of,
    elapse,
    furnish,
    house_entry,
    house_of,
    refresh,
    set_winter,
    setup_entry,
    setup_house,
    setup_room,
)

HEATER = "climate.heater"
HEATER_2 = "climate.heater_2"
# 5 minutes of heating are enough to enter winter in these tests.
QUICK = {CONF_WINTER_HEATING_MIN: 5}


@pytest.fixture(autouse=True)
async def utc(hass: HomeAssistant) -> None:
    """Days start at midnight UTC, so dates in the tests read as written."""
    await hass.config.async_set_time_zone("UTC")


def _heat(hass: HomeAssistant, heating: bool = True, entity_id: str = HEATER) -> None:
    hass.states.async_set(
        entity_id, "heat", {"hvac_action": "heating" if heating else "idle"}
    )


async def _tick(hass: HomeAssistant, entry, freezer, seconds: int) -> dict:
    freezer.tick(seconds)
    return await refresh(hass, entry)


# ── settings ─────────────────────────────────────────────────────────────────
@pytest.mark.parametrize(
    ("month", "start", "end", "expected"),
    [
        (5, 4, 10, True),
        (4, 4, 10, True),
        (10, 4, 10, False),
        (11, 10, 4, True),
        (2, 10, 4, True),
        (4, 10, 4, False),
        (7, 10, 4, False),
    ],
)
def test_month_in_range(month: int, start: int, end: int, expected: bool) -> None:
    assert month_in_range(month, start, end) is expected


async def test_default_settings(hass: HomeAssistant) -> None:
    entry = await setup_house(hass)
    house = house_of(hass)

    assert house.climates == []
    assert house.heating_threshold_s == 30 * 60
    assert house.summer_idle_days == 7
    assert house.winter_start_month == 10
    assert house.summer_start_month == 4
    assert house.reminder_interval_s == 10 * 60
    assert house.max_reminders == 3
    assert house.winter_max_open_s == 600
    assert house.winter is False
    assert house.source is None
    assert house.device_info["name"] == entry.title


async def test_options_override_the_settings(hass: HomeAssistant) -> None:
    await setup_house(
        hass,
        climates=[HEATER],
        options={
            CONF_WINTER_HEATING_MIN: 45,
            CONF_SUMMER_IDLE_DAYS: 3,
            # Months come from a dropdown, as text.
            CONF_WINTER_START_MONTH: "11",
            CONF_SUMMER_START_MONTH: "5",
            CONF_WINTER_REMINDER_INTERVAL: 20,
            CONF_WINTER_MAX_REMINDERS: 1,
        },
    )
    house = house_of(hass)

    assert house.climates == [HEATER]
    assert house.heating_threshold_s == 45 * 60
    assert house.summer_idle_days == 3
    assert house.winter_start_month == 11
    assert house.summer_start_month == 5
    assert house.reminder_interval_s == 20 * 60
    assert house.max_reminders == 1
    assert house.auto_allowed(True, 12) is True
    assert house.auto_allowed(True, 5) is False
    assert house.auto_allowed(False, 5) is True
    assert house.auto_allowed(False, 12) is False


# ── manual season ────────────────────────────────────────────────────────────
async def test_loading_the_house_tells_the_rooms(
    hass: HomeAssistant, season_signals: list
) -> None:
    await setup_house(hass)

    assert season_signals == [True]


async def test_manual_switch(
    hass: HomeAssistant, area_id: str, hass_storage: dict, season_signals: list
) -> None:
    furnish(hass, area_id)
    entry = await setup_house(hass)
    room = await setup_room(hass, area_id)
    house = house_of(hass)
    season_signals.clear()

    await set_winter(hass)

    assert season_signals == [True]

    assert house.winter is True
    assert house.source == SOURCE_MANUAL
    assert house.changed_at is not None
    stored = hass_storage[f"{DOMAIN}_{entry.entry_id}"]["data"]
    assert stored["winter"] is True
    assert stored["source"] == SOURCE_MANUAL
    # The rooms are told.
    assert (await refresh(hass, room))["winter"] is True


async def test_manual_switch_to_the_same_season_changes_nothing(
    hass: HomeAssistant, freezer
) -> None:
    await setup_house(hass)
    house = house_of(hass)
    await set_winter(hass)
    changed_at = house.changed_at

    freezer.tick(3600)
    await set_winter(hass)

    assert house.changed_at == changed_at


# ── heating time ─────────────────────────────────────────────────────────────
async def test_heating_time_adds_up(hass: HomeAssistant, freezer) -> None:
    _heat(hass)
    entry = await setup_house(hass, climates=[HEATER])
    assert house_of(hass).data == {
        "winter": False,
        "heating_now": True,
        "heating_minutes": 0.0,
        "idle_days": 0,
    }

    data = await _tick(hass, entry, freezer, 300)
    assert data["heating_minutes"] == 5.0

    # The heater stops: what is counted stays, nothing more is added.
    _heat(hass, False)
    data = await refresh(hass, entry)
    assert data["heating_now"] is False
    assert data["heating_minutes"] == 5.0
    data = await _tick(hass, entry, freezer, 300)
    assert data["heating_minutes"] == 5.0


async def test_a_long_gap_is_not_counted_as_heating(hass: HomeAssistant, freezer) -> None:
    _heat(hass)
    entry = await setup_house(hass, climates=[HEATER])

    # A suspended host says nothing about the heater: 5 minutes at most.
    data = await _tick(hass, entry, freezer, 3600)

    assert data["heating_minutes"] == 5.0


async def test_several_heaters_count_once(hass: HomeAssistant, freezer) -> None:
    _heat(hass)
    _heat(hass, entity_id=HEATER_2)
    entry = await setup_house(hass, climates=[HEATER, HEATER_2])

    data = await _tick(hass, entry, freezer, 300)

    assert data["heating_minutes"] == 5.0


@pytest.mark.parametrize(
    ("state", "attributes", "heating"),
    [
        ("heat", {"hvac_action": "heating"}, True),
        ("heat", {"hvac_action": "preheating"}, True),
        # In `heat` mode, but the action says it is not heating.
        ("heat", {"hvac_action": "idle"}, False),
        ("cool", {"hvac_action": "cooling"}, False),
        # No action exposed: the mode is all there is.
        ("heat", {}, True),
        ("off", {}, False),
        ("unavailable", {}, False),
        ("unknown", {}, False),
    ],
)
async def test_what_counts_as_heating(
    hass: HomeAssistant, state: str, attributes: dict, heating: bool
) -> None:
    hass.states.async_set(HEATER, state, attributes)
    await setup_house(hass, climates=[HEATER])

    assert house_of(hass).data["heating_now"] is heating


async def test_a_heater_change_refreshes_the_house(hass: HomeAssistant, freezer) -> None:
    _heat(hass, False)
    await setup_house(hass, climates=[HEATER])
    assert house_of(hass).data["heating_now"] is False

    _heat(hass)
    await elapse(hass, freezer, 11)

    assert house_of(hass).data["heating_now"] is True


async def test_counter_restarts_every_day(hass: HomeAssistant, freezer) -> None:
    freezer.move_to("2026-11-10 12:00:00+00:00")
    _heat(hass)
    entry = await setup_house(hass, climates=[HEATER])
    await _tick(hass, entry, freezer, 300)
    _heat(hass, False)
    assert (await refresh(hass, entry))["heating_minutes"] == 5.0

    freezer.move_to("2026-11-11 08:00:00+00:00")
    data = await refresh(hass, entry)

    assert data["heating_minutes"] == 0.0
    assert house_of(hass)._last_heat_day == date(2026, 11, 10)


async def test_heating_across_midnight_is_split(hass: HomeAssistant, freezer) -> None:
    freezer.move_to("2026-11-10 23:58:00+00:00")
    _heat(hass)
    entry = await setup_house(hass, climates=[HEATER])

    freezer.move_to("2026-11-11 00:03:00+00:00")
    data = await refresh(hass, entry)

    # Only what was heated since midnight belongs to the new day.
    assert data["heating_minutes"] == 3.0
    assert house_of(hass)._last_heat_day == date(2026, 11, 11)


async def test_a_time_zone_change_starts_a_new_day(hass: HomeAssistant, freezer) -> None:
    freezer.move_to("2026-11-10 23:30:00+00:00")
    _heat(hass)
    entry = await setup_house(hass, climates=[HEATER])

    # 23:35 UTC is already the 11th in Paris: the day changes without a midnight
    # between the two ticks.
    await hass.config.async_set_time_zone("Europe/Paris")
    data = await _tick(hass, entry, freezer, 60)

    assert house_of(hass)._day == date(2026, 11, 11)
    # One minute of heating, not everything since the Paris midnight.
    assert data["heating_minutes"] == 1.0


# ── automatic winter ─────────────────────────────────────────────────────────
async def test_automatic_winter(
    hass: HomeAssistant,
    area_id: str,
    freezer,
    alerts: list,
    hass_storage: dict,
    season_signals: list,
) -> None:
    freezer.move_to("2026-11-10 12:00:00+00:00")
    furnish(hass, area_id)
    _heat(hass)
    entry = await setup_house(hass, climates=[HEATER], options=QUICK)
    room = await setup_room(hass, area_id)
    house = house_of(hass)

    await _tick(hass, entry, freezer, 240)
    assert house.winter is False
    season_signals.clear()

    data = await _tick(hass, entry, freezer, 60)

    assert season_signals == [True]

    assert data["winter"] is True
    assert house.winter is True
    assert house.source == SOURCE_AUTO
    assert [e.data for e in alerts] == [
        {
            "entry_id": entry.entry_id,
            "type": ALERT_SEASON,
            "area_id": None,
            "area_name": None,
            "mode": "winter",
            "heating_minutes": 5.0,
            "idle_days": 0,
        }
    ]
    assert hass_storage[f"{DOMAIN}_{entry.entry_id}"]["data"]["winter"] is True
    assert (await refresh(hass, room))["winter"] is True

    # Already in winter: no further event.
    await _tick(hass, entry, freezer, 300)
    assert len(alerts) == 1


async def test_no_automatic_winter_outside_its_months(
    hass: HomeAssistant, freezer, alerts: list
) -> None:
    freezer.move_to("2026-07-10 12:00:00+00:00")
    _heat(hass)
    entry = await setup_house(hass, climates=[HEATER], options=QUICK)

    await _tick(hass, entry, freezer, 300)
    await _tick(hass, entry, freezer, 300)

    assert house_of(hass).winter is False
    assert alerts == []


async def test_no_automatic_change_without_climates(
    hass: HomeAssistant, freezer, alerts: list
) -> None:
    freezer.move_to("2026-11-10 12:00:00+00:00")
    entry = await setup_house(hass, options=QUICK)
    house_of(hass)._heating_s = 3600

    await _tick(hass, entry, freezer, 60)

    assert house_of(hass).winter is False
    assert alerts == []


async def test_a_manual_change_wins_until_the_next_day(hass: HomeAssistant, freezer) -> None:
    freezer.move_to("2026-11-10 12:00:00+00:00")
    _heat(hass)
    entry = await setup_house(hass, climates=[HEATER], options=QUICK)
    house = house_of(hass)
    await set_winter(hass)
    await set_winter(hass, False)

    # Enough heating to switch, but the user said "summer" today.
    await _tick(hass, entry, freezer, 300)
    await _tick(hass, entry, freezer, 300)
    assert house.winter is False

    freezer.move_to("2026-11-11 08:00:00+00:00")
    await refresh(hass, entry)
    await _tick(hass, entry, freezer, 300)

    assert house.winter is True
    assert house.source == SOURCE_AUTO


async def test_no_automatic_change_while_home_assistant_is_stopped(
    hass: HomeAssistant, freezer
) -> None:
    freezer.move_to("2026-11-10 12:00:00+00:00")
    _heat(hass)
    entry = await setup_house(hass, climates=[HEATER], options=QUICK)
    hass.set_state(CoreState.not_running)
    try:
        await _tick(hass, entry, freezer, 300)
        assert house_of(hass).winter is False
    finally:
        hass.set_state(CoreState.running)

    await refresh(hass, entry)
    assert house_of(hass).winter is True


# ── automatic summer ─────────────────────────────────────────────────────────
async def _winter_house(hass: HomeAssistant, freezer, start: str, **options):
    """A house switched to winter by hand on `start`, its heater idle."""
    freezer.move_to(f"{start} 12:00:00+00:00")
    _heat(hass, False)
    entry = await setup_house(hass, climates=[HEATER], options=options)
    await set_winter(hass)
    return entry


async def test_automatic_summer(hass: HomeAssistant, freezer, alerts: list) -> None:
    entry = await _winter_house(hass, freezer, "2026-04-20")
    house = house_of(hass)

    # Six full days without heating: not yet.
    freezer.move_to("2026-04-27 12:00:00+00:00")
    data = await refresh(hass, entry)
    assert data["idle_days"] == 6
    assert house.winter is True

    freezer.move_to("2026-04-28 12:00:00+00:00")
    data = await refresh(hass, entry)

    assert house.winter is False
    assert house.source == SOURCE_AUTO
    assert data["winter"] is False
    assert [(e.data["type"], e.data["mode"], e.data["idle_days"]) for e in alerts] == [
        (ALERT_SEASON, "summer", 7)
    ]


async def test_a_manual_winter_is_not_undone_by_the_months_before_it(
    hass: HomeAssistant, freezer, hass_storage: dict
) -> None:
    freezer.move_to("2026-05-20 12:00:00+00:00")
    _heat(hass, False)
    entry = house_entry(climates=[HEATER])
    key = f"{DOMAIN}_{entry.entry_id}"
    # No heating since March.
    hass_storage[key] = {
        "version": 1,
        "minor_version": 1,
        "key": key,
        "data": {"day": "2026-05-20", "last_heat_day": "2026-03-01"},
    }
    await setup_entry(hass, entry)
    await set_winter(hass)

    # The next day, when the automation may act again.
    freezer.move_to("2026-05-21 12:00:00+00:00")
    data = await refresh(hass, entry)

    assert data["idle_days"] == 0
    assert house_of(hass).winter is True


async def test_idle_days_are_configurable(hass: HomeAssistant, freezer) -> None:
    entry = await _winter_house(hass, freezer, "2026-04-20", **{CONF_SUMMER_IDLE_DAYS: 2})

    freezer.move_to("2026-04-23 12:00:00+00:00")
    await refresh(hass, entry)

    assert house_of(hass).winter is False


async def test_automatic_summer_can_be_disabled(hass: HomeAssistant, freezer) -> None:
    entry = await _winter_house(hass, freezer, "2026-04-20", **{CONF_SUMMER_IDLE_DAYS: 0})

    freezer.move_to("2026-06-20 12:00:00+00:00")
    await refresh(hass, entry)

    assert house_of(hass).winter is True


async def test_no_automatic_summer_outside_its_months(hass: HomeAssistant, freezer) -> None:
    entry = await _winter_house(hass, freezer, "2026-12-01")

    freezer.move_to("2026-12-20 12:00:00+00:00")
    data = await refresh(hass, entry)

    assert data["idle_days"] == 18
    assert house_of(hass).winter is True


async def test_heating_restarts_the_idle_days(hass: HomeAssistant, freezer) -> None:
    entry = await _winter_house(hass, freezer, "2026-04-20")

    freezer.move_to("2026-04-25 12:00:00+00:00")
    _heat(hass)
    await refresh(hass, entry)
    await _tick(hass, entry, freezer, 300)
    _heat(hass, False)
    await refresh(hass, entry)

    freezer.move_to("2026-04-28 12:00:00+00:00")
    data = await refresh(hass, entry)

    assert data["idle_days"] == 2
    assert house_of(hass).winter is True


async def test_unreadable_heaters_are_not_idle_days(hass: HomeAssistant, freezer) -> None:
    entry = await _winter_house(hass, freezer, "2026-04-20")
    hass.states.async_set(HEATER, "unavailable")

    for day in range(21, 31):
        freezer.move_to(f"2026-04-{day} 12:00:00+00:00")
        data = await refresh(hass, entry)

    # A dead integration is no information, not a week without heating.
    assert data["idle_days"] == 0
    assert house_of(hass).winter is True


async def test_no_idle_days_before_any_heating(hass: HomeAssistant) -> None:
    await setup_house(hass)

    assert house_of(hass).idle_days(date(2026, 4, 20)) == 0


# ── persistence ──────────────────────────────────────────────────────────────
async def test_state_is_restored(hass: HomeAssistant, freezer, hass_storage: dict) -> None:
    freezer.move_to("2026-11-10 12:00:00+00:00")
    _heat(hass, False)
    entry = house_entry(climates=[HEATER])
    key = f"{DOMAIN}_{entry.entry_id}"
    hass_storage[key] = {
        "version": 1,
        "minor_version": 1,
        "key": key,
        "data": {
            "winter": True,
            "source": SOURCE_AUTO,
            "changed_at": "2026-11-02T07:00:00+00:00",
            "day": "2026-11-10",
            "heating_s": 600.0,
            "last_heat_day": "2026-11-08",
            "manual_block_day": "2026-11-01",
        },
    }

    await setup_entry(hass, entry)
    house = house_of(hass)

    assert house.winter is True
    assert house.source == SOURCE_AUTO
    assert house.changed_at == "2026-11-02T07:00:00+00:00"
    assert house._manual_block_day == date(2026, 11, 1)
    assert house.data["heating_minutes"] == 10.0
    assert house.data["idle_days"] == 1


async def test_unreadable_stored_days_are_dropped(
    hass: HomeAssistant, freezer, hass_storage: dict
) -> None:
    freezer.move_to("2026-11-10 12:00:00+00:00")
    entry = house_entry()
    key = f"{DOMAIN}_{entry.entry_id}"
    hass_storage[key] = {
        "version": 1,
        "minor_version": 1,
        "key": key,
        "data": {"day": "someday", "last_heat_day": "never", "heating_s": 120},
    }

    await setup_entry(hass, entry)
    house = house_of(hass)

    assert house._day == date(2026, 11, 10)
    assert house._last_heat_day is None
    assert house.data["heating_minutes"] == 2.0


async def test_yesterdays_counter_is_not_restored(
    hass: HomeAssistant, freezer, hass_storage: dict
) -> None:
    freezer.move_to("2026-11-10 12:00:00+00:00")
    entry = house_entry()
    key = f"{DOMAIN}_{entry.entry_id}"
    hass_storage[key] = {
        "version": 1,
        "minor_version": 1,
        "key": key,
        "data": {"day": "2026-11-09", "heating_s": 7200.0},
    }

    await setup_entry(hass, entry)

    assert house_of(hass).data["heating_minutes"] == 0.0


async def test_heating_time_is_saved_along_the_way(
    hass: HomeAssistant, freezer, hass_storage: dict
) -> None:
    _heat(hass)
    entry = await setup_house(hass, climates=[HEATER])
    key = f"{DOMAIN}_{entry.entry_id}"
    # Nothing to write yet.
    assert key not in hass_storage

    def stored() -> float:
        return hass_storage[key]["data"]["heating_s"]

    await _tick(hass, entry, freezer, 60)
    assert stored() == 60.0

    # Batched: not more than one write a minute.
    await _tick(hass, entry, freezer, 30)
    assert stored() == 60.0
    await _tick(hass, entry, freezer, 30)
    assert stored() == 120.0


async def test_heating_time_is_saved_by_the_heartbeat(
    hass: HomeAssistant, freezer, hass_storage: dict
) -> None:
    """The periodic refresh alone must be enough to get the counter on disk."""
    _heat(hass)
    entry = await setup_house(hass, climates=[HEATER])
    key = f"{DOMAIN}_{entry.entry_id}"

    for _ in range(5):
        await elapse(hass, freezer, 61)

    assert hass_storage[key]["data"]["heating_s"] == house_of(hass)._heating_s
    assert house_of(hass)._heating_s >= 240


async def test_nothing_is_written_while_nothing_changes(hass: HomeAssistant, freezer) -> None:
    _heat(hass)
    entry = await setup_house(hass, climates=[HEATER])
    await _tick(hass, entry, freezer, 60)
    _heat(hass, False)
    await _tick(hass, entry, freezer, 60)
    saved_at = house_of(hass)._saved_at

    for _ in range(5):
        await _tick(hass, entry, freezer, 600)

    assert house_of(hass)._saved_at == saved_at


async def test_a_clock_set_back_does_not_block_the_saves(
    hass: HomeAssistant, freezer, hass_storage: dict
) -> None:
    freezer.move_to("2026-11-10 12:00:00+00:00")
    _heat(hass)
    entry = await setup_house(hass, climates=[HEATER])
    key = f"{DOMAIN}_{entry.entry_id}"
    await _tick(hass, entry, freezer, 60)

    # The last write is now "in the future".
    freezer.move_to("2026-11-10 11:00:00+00:00")
    await refresh(hass, entry)
    await _tick(hass, entry, freezer, 30)

    assert hass_storage[key]["data"]["heating_s"] == 90.0


async def test_state_is_saved_on_unload(hass: HomeAssistant, freezer, hass_storage: dict) -> None:
    freezer.move_to("2026-11-10 12:00:00+00:00")
    _heat(hass)
    entry = await setup_house(hass, climates=[HEATER])
    await _tick(hass, entry, freezer, 300)
    house = coordinator_of(hass, entry)

    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()

    assert house._unsub_state is None
    assert hass_storage[f"{DOMAIN}_{entry.entry_id}"]["data"] == {
        "winter": False,
        "source": None,
        "changed_at": None,
        "day": "2026-11-10",
        "heating_s": 300.0,
        "last_heat_day": "2026-11-10",
        "manual_block_day": None,
    }
