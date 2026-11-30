"""Winter alert: per window, on the open time alone, with reminders."""
from __future__ import annotations

from homeassistant.core import HomeAssistant

from custom_components.window_airing.const import (
    ALERT_AIRING,
    CONF_WINTER_MAX_REMINDERS,
    CONF_WINTER_REMINDER_INTERVAL,
    REASON_MAX_DURATION,
)

from .helpers import (
    DOOR,
    WINDOW,
    add_entity,
    coordinator_of,
    furnish,
    house_of,
    refresh,
    set_winter,
    settle,
    setup_house,
    setup_room,
)


async def _winter_room(hass: HomeAssistant, area_id: str, **house_options):
    """A room with two contacts, in a home switched to winter."""
    furnish(hass, area_id, indoor="20.0")
    add_entity(hass, DOOR, "off", area_id=area_id, device_class="door")
    await setup_house(hass, options=house_options)
    entry = await setup_room(hass, area_id)
    await set_winter(hass)
    await refresh(hass, entry)
    return entry


async def _open(hass: HomeAssistant, entry, entity_id: str = WINDOW) -> None:
    hass.states.async_set(entity_id, "on", hass.states.get(entity_id).attributes)
    await refresh(hass, entry)


async def _wait(hass: HomeAssistant, entry, freezer, seconds: int) -> dict:
    freezer.tick(seconds)
    return await refresh(hass, entry)


async def test_room_follows_the_house_season(hass: HomeAssistant, area_id: str) -> None:
    furnish(hass, area_id)
    await setup_house(hass)
    entry = await setup_room(hass, area_id)
    assert coordinator_of(hass, entry).winter is False

    await set_winter(hass)
    assert coordinator_of(hass, entry).winter is True
    assert (await refresh(hass, entry))["winter"] is True


async def test_room_re_evaluates_when_the_season_changes(
    hass: HomeAssistant, area_id: str, freezer
) -> None:
    furnish(hass, area_id)
    await setup_house(hass)
    entry = await setup_room(hass, area_id)
    await settle(hass, freezer)
    assert coordinator_of(hass, entry).data["winter"] is False

    # No explicit refresh here: the house's signal is what triggers it.
    await set_winter(hass)

    assert coordinator_of(hass, entry).data["winter"] is True


async def test_room_without_a_house_stays_in_summer(hass: HomeAssistant, area_id: str) -> None:
    furnish(hass, area_id)
    entry = await setup_room(hass, area_id)

    assert coordinator_of(hass, entry).winter is False
    assert coordinator_of(hass, entry).data["winter"] is False
    assert coordinator_of(hass, entry).data["overdue_ids"] == []


async def test_the_temperature_does_not_matter_in_winter(
    hass: HomeAssistant, area_id: str, freezer, alerts: list
) -> None:
    # Indoor == outdoor: in summer this would alert after the notify delay.
    entry = await _winter_room(hass, area_id)
    await _open(hass, entry)

    data = await _wait(hass, entry, freezer, 599)

    assert data["open_delayed_notify"] is True
    assert data["overdue_ids"] == []
    assert data["airing_reasons"] == []
    assert alerts == []


async def test_alert_after_the_maximum_open_time(
    hass: HomeAssistant, area_id: str, freezer, alerts: list
) -> None:
    entry = await _winter_room(hass, area_id)
    await _open(hass, entry)

    data = await _wait(hass, entry, freezer, 601)

    assert data["overdue_ids"] == [WINDOW]
    assert data["airing_reasons"] == [REASON_MAX_DURATION]
    assert len(alerts) == 1
    event = alerts[0].data
    assert event["type"] == ALERT_AIRING
    assert event["winter"] is True
    assert event["reasons"] == [REASON_MAX_DURATION]
    assert event["window_ids"] == [WINDOW]
    assert event["windows"] == ["living room window"]
    assert event["reminder"] == 0
    assert event["open_minutes"] == 10


async def test_maximum_open_time_is_the_house_setting(
    hass: HomeAssistant, area_id: str, freezer, alerts: list
) -> None:
    entry = await _winter_room(hass, area_id)
    house_of(hass).winter_max_open_s = 120
    await _open(hass, entry)

    await _wait(hass, entry, freezer, 121)

    assert [e.data["open_minutes"] for e in alerts] == [2]


async def test_reminders_until_the_maximum(
    hass: HomeAssistant, area_id: str, freezer, alerts: list
) -> None:
    entry = await _winter_room(hass, area_id)
    await _open(hass, entry)
    await _wait(hass, entry, freezer, 601)
    assert len(alerts) == 1

    # Nothing between two reminders.
    await _wait(hass, entry, freezer, 300)
    assert len(alerts) == 1

    for _ in range(6):
        await _wait(hass, entry, freezer, 601)

    # The first alert, then the three default reminders, then silence.
    assert [e.data["reminder"] for e in alerts] == [0, 1, 2, 3]
    assert [e.data["open_minutes"] for e in alerts] == [10, 25, 35, 45]


async def test_reminder_right_at_the_interval(
    hass: HomeAssistant, area_id: str, freezer, alerts: list
) -> None:
    entry = await _winter_room(hass, area_id)
    await _open(hass, entry)
    await _wait(hass, entry, freezer, 600)
    assert [e.data["reminder"] for e in alerts] == [0]

    await _wait(hass, entry, freezer, 599)
    assert len(alerts) == 1
    await _wait(hass, entry, freezer, 1)
    assert [e.data["reminder"] for e in alerts] == [0, 1]


async def test_reminders_are_configurable(
    hass: HomeAssistant, area_id: str, freezer, alerts: list
) -> None:
    entry = await _winter_room(
        hass,
        area_id,
        **{CONF_WINTER_REMINDER_INTERVAL: 1, CONF_WINTER_MAX_REMINDERS: 1},
    )
    await _open(hass, entry)
    await _wait(hass, entry, freezer, 601)

    for _ in range(4):
        await _wait(hass, entry, freezer, 61)

    assert [e.data["reminder"] for e in alerts] == [0, 1]


async def test_no_reminder_when_disabled(
    hass: HomeAssistant, area_id: str, freezer, alerts: list
) -> None:
    entry = await _winter_room(hass, area_id, **{CONF_WINTER_MAX_REMINDERS: 0})
    await _open(hass, entry)
    await _wait(hass, entry, freezer, 601)

    for _ in range(3):
        await _wait(hass, entry, freezer, 601)

    assert [e.data["reminder"] for e in alerts] == [0]


async def test_each_window_has_its_own_alert(
    hass: HomeAssistant, area_id: str, freezer, alerts: list
) -> None:
    entry = await _winter_room(hass, area_id)
    coordinator = coordinator_of(hass, entry)
    await _open(hass, entry, WINDOW)
    await _wait(hass, entry, freezer, 300)
    await _open(hass, entry, DOOR)

    # 10 min for the window, 5 for the door.
    await _wait(hass, entry, freezer, 301)
    assert [e.data["window_ids"] for e in alerts] == [[WINDOW]]
    # Only the overdue window is pointed at, not every open one.
    assert coordinator.alert_windows(ALERT_AIRING) == [WINDOW]

    # 15 min for the window (no reminder yet), 10 for the door.
    await _wait(hass, entry, freezer, 300)
    assert [e.data["window_ids"] for e in alerts] == [[WINDOW], [DOOR]]
    assert alerts[1].data["reminder"] == 0
    assert alerts[1].data["windows"] == ["living room door"]
    assert coordinator.alert_windows(ALERT_AIRING) == [WINDOW, DOOR]


async def test_windows_due_together_share_one_alert(
    hass: HomeAssistant, area_id: str, freezer, alerts: list
) -> None:
    entry = await _winter_room(hass, area_id)
    await _open(hass, entry, WINDOW)
    await _open(hass, entry, DOOR)

    await _wait(hass, entry, freezer, 601)

    assert [e.data["window_ids"] for e in alerts] == [[WINDOW, DOOR]]


async def test_shared_alert_carries_the_highest_reminder(
    hass: HomeAssistant, area_id: str, freezer, alerts: list
) -> None:
    entry = await _winter_room(hass, area_id)
    await _open(hass, entry, WINDOW)
    await _wait(hass, entry, freezer, 601)  # window: first alert
    await _open(hass, entry, DOOR)

    # Window: first reminder. Door: first alert. Same evaluation.
    await _wait(hass, entry, freezer, 601)

    assert alerts[1].data["window_ids"] == [WINDOW, DOOR]
    assert alerts[1].data["reminder"] == 1
    # Counted from the oldest opening.
    assert alerts[1].data["open_minutes"] == 20


async def test_closing_a_window_rearms_it_alone(
    hass: HomeAssistant, area_id: str, freezer, alerts: list
) -> None:
    entry = await _winter_room(hass, area_id)
    coordinator = coordinator_of(hass, entry)
    await _open(hass, entry, WINDOW)
    await _open(hass, entry, DOOR)
    await _wait(hass, entry, freezer, 601)
    assert set(coordinator._winter_alerts) == {WINDOW, DOOR}

    hass.states.async_set(WINDOW, "off")
    await refresh(hass, entry)
    assert set(coordinator._winter_alerts) == {DOOR}

    # Reopened: it starts over with a first alert, the door goes on with reminders.
    await _open(hass, entry, WINDOW)
    await _wait(hass, entry, freezer, 601)
    assert alerts[-1].data["window_ids"] == [WINDOW, DOOR]
    assert coordinator._winter_alerts[WINDOW]["count"] == 1
    assert coordinator._winter_alerts[DOOR]["count"] == 2


async def test_unreadable_reminder_time_does_not_block(
    hass: HomeAssistant, area_id: str, freezer, alerts: list
) -> None:
    entry = await _winter_room(hass, area_id)
    await _open(hass, entry)
    await _wait(hass, entry, freezer, 601)
    coordinator_of(hass, entry)._winter_alerts[WINDOW]["last"] = "not a date"

    await _wait(hass, entry, freezer, 1)

    assert [e.data["reminder"] for e in alerts] == [0, 1]


async def test_back_to_summer_forgets_the_winter_alerts(
    hass: HomeAssistant, area_id: str, freezer, alerts: list
) -> None:
    entry = await _winter_room(hass, area_id)
    coordinator = coordinator_of(hass, entry)
    await _open(hass, entry)
    await _wait(hass, entry, freezer, 601)
    assert coordinator._winter_alerts

    await set_winter(hass, False)
    data = await refresh(hass, entry)

    assert coordinator._winter_alerts == {}
    assert data["overdue_ids"] == []
    # Summer rules apply again: indoor == outdoor, open for a long time.
    assert data["airing_reasons"] == ["delta_low"]
    assert [e.data["winter"] for e in alerts] == [True, False]
