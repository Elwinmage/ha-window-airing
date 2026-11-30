"""Config flow (room or house) and both options flows."""
from __future__ import annotations

import pytest
from homeassistant.config_entries import SOURCE_USER
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import device_registry as dr
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.window_airing.config_flow import _area_temp_platforms
from custom_components.window_airing.const import (
    CONF_AREA,
    CONF_DEVICE_CLASSES,
    CONF_ENTRY_TYPE,
    CONF_EXCLUDE_ENTITIES,
    CONF_EXCLUDE_PLATFORMS,
    CONF_EXTERIOR_TEMP,
    CONF_HEATING_CLIMATES,
    CONF_MANAGE_CLIM,
    CONF_OPEN_DELAY,
    CONF_OVERRIDE_CLIM,
    CONF_OVERRIDE_INDOOR,
    CONF_OVERRIDE_WINDOWS,
    CONF_RAIN_ALERT,
    CONF_RAIN_MM_THRESHOLD,
    CONF_RAIN_SENSOR,
    CONF_SUMMER_IDLE_DAYS,
    CONF_SUMMER_START_MONTH,
    CONF_THRESHOLD,
    CONF_USE_TREND,
    CONF_WEATHER,
    CONF_WEATHER_RAIN_STATES,
    CONF_WINTER_CUT_HEAT_ONLY,
    CONF_WINTER_HEATING_MIN,
    CONF_WINTER_MAX_REMINDERS,
    CONF_WINTER_REMINDER_INTERVAL,
    CONF_WINTER_START_MONTH,
    DEFAULT_DEVICE_CLASSES,
    DEFAULT_EXCLUDE_PLATFORMS,
    DEFAULT_WEATHER_RAIN_STATES,
    DOMAIN,
    ENTRY_HOUSE,
    HOUSE_UNIQUE_ID,
)

from .helpers import (
    AC_ATTRS,
    CLIMATE,
    DOOR,
    INDOOR,
    OUTDOOR,
    RAIN,
    WEATHER,
    WINDOW,
    add_entity,
    coordinator_of,
    furnish,
    house_of,
    make_area,
    setup_house,
    setup_room,
)

HEATER = "climate.heater"


async def _start(hass: HomeAssistant) -> dict:
    return await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})


async def _next(hass: HomeAssistant, result: dict, user_input: dict) -> dict:
    result = await hass.config_entries.flow.async_configure(result["flow_id"], user_input)
    await hass.async_block_till_done()
    return result


def _field(result: dict, key: str):
    """Selector of one field of the form shown by a flow step."""
    for marker, selector in result["data_schema"].schema.items():
        if marker.schema == key:
            return marker, selector
    raise AssertionError(f"no {key} field in the form")


# ── config flow ──────────────────────────────────────────────────────────────
async def test_menu_offers_room_or_house(hass: HomeAssistant) -> None:
    result = await _start(hass)

    assert result["type"] is FlowResultType.MENU
    assert result["step_id"] == "user"
    assert result["menu_options"] == ["room", "house"]


async def test_create_the_house(hass: HomeAssistant) -> None:
    result = await _next(hass, await _start(hass), {"next_step_id": "house"})
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "house"

    result = await _next(hass, result, {CONF_HEATING_CLIMATES: [HEATER]})

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "House"
    assert result["data"] == {
        CONF_ENTRY_TYPE: ENTRY_HOUSE,
        CONF_HEATING_CLIMATES: [HEATER],
    }
    assert result["result"].unique_id == HOUSE_UNIQUE_ID
    assert house_of(hass).climates == [HEATER]


@pytest.mark.parametrize(
    ("language", "title"),
    [("fr", "Maison"), ("fr-CA", "Maison"), ("de", "House"), ("en", "House")],
)
async def test_house_title_follows_the_language(
    hass: HomeAssistant, language: str, title: str
) -> None:
    hass.config.language = language
    result = await _next(hass, await _start(hass), {"next_step_id": "house"})

    result = await _next(hass, result, {})

    assert result["title"] == title
    assert result["data"][CONF_HEATING_CLIMATES] == []


async def test_only_one_house(hass: HomeAssistant) -> None:
    # Two flows reach the house form before either is submitted.
    first = await _next(hass, await _start(hass), {"next_step_id": "house"})
    second = await _next(hass, await _start(hass), {"next_step_id": "house"})
    assert (await _next(hass, first, {}))["type"] is FlowResultType.CREATE_ENTRY

    result = await _next(hass, second, {})

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"


async def test_create_a_room(hass: HomeAssistant, area_id: str) -> None:
    furnish(hass, area_id)
    result = await _next(hass, await _start(hass), {"next_step_id": "room"})
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "room"

    result = await _next(
        hass, result, {CONF_AREA: area_id, CONF_EXTERIOR_TEMP: OUTDOOR, CONF_RAIN_SENSOR: RAIN}
    )

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Living room"
    assert result["data"] == {
        CONF_AREA: area_id,
        CONF_EXTERIOR_TEMP: OUTDOOR,
        CONF_RAIN_SENSOR: RAIN,
    }
    assert result["result"].unique_id == area_id
    assert coordinator_of(hass, result["result"]).windows == [WINDOW]


async def test_room_without_a_rain_sensor(hass: HomeAssistant, area_id: str) -> None:
    furnish(hass, area_id)
    result = await _next(hass, await _start(hass), {"next_step_id": "room"})

    result = await _next(hass, result, {CONF_AREA: area_id, CONF_EXTERIOR_TEMP: WEATHER})

    assert result["data"] == {CONF_AREA: area_id, CONF_EXTERIOR_TEMP: WEATHER}


async def test_room_of_an_unknown_area_is_named_after_its_id(hass: HomeAssistant) -> None:
    result = await _next(hass, await _start(hass), {"next_step_id": "room"})

    result = await _next(hass, result, {CONF_AREA: "attic", CONF_EXTERIOR_TEMP: OUTDOOR})

    assert result["title"] == "attic"


async def test_with_a_house_the_flow_goes_straight_to_the_room(hass: HomeAssistant) -> None:
    await setup_house(hass)

    result = await _start(hass)

    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "room"


async def test_one_entry_per_room(hass: HomeAssistant, area_id: str) -> None:
    furnish(hass, area_id)
    await setup_room(hass, area_id)
    result = await _next(hass, await _start(hass), {"next_step_id": "room"})

    result = await _next(hass, result, {CONF_AREA: area_id, CONF_EXTERIOR_TEMP: OUTDOOR})

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"


# ── room options ─────────────────────────────────────────────────────────────
async def test_room_options_show_what_is_discovered(hass: HomeAssistant, area_id: str) -> None:
    furnish(hass, area_id)
    add_entity(
        hass, "sensor.delta_helper", "3", area_id=area_id,
        platform="template", device_class="temperature",
    )
    add_entity(hass, DOOR, "off", area_id=area_id, device_class="door")
    entry = await setup_room(
        hass,
        area_id,
        data={CONF_RAIN_SENSOR: RAIN},
        options={CONF_EXCLUDE_ENTITIES: [DOOR]},
    )

    result = await hass.config_entries.options.async_init(entry.entry_id)

    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "init"
    assert result["description_placeholders"]["discovered"].split("\n") == [
        f"- **Window contacts** (auto): `{WINDOW}` (living room window)",
        f"- **Indoor temperature** (auto): `{INDOOR}` (living room temperature)",
        "- **Climate** (auto): none",
        f"- **Outdoor temperature**: `{OUTDOOR}` (outdoor temperature)",
        # No state: nothing to add to its id.
        f"- **Rain sensor**: `{RAIN}`",
        "- **Weather**: none",
        f"- **Excluded from discovery**: `{DOOR}` (excluded entity), "
        "`sensor.delta_helper` (excluded integration `template`)",
    ]


async def test_room_options_recap_in_french(hass: HomeAssistant, area_id: str) -> None:
    hass.config.language = "fr"
    furnish(hass, area_id)
    add_entity(hass, CLIMATE, "off", area_id=area_id, attributes=AC_ATTRS)
    entry = await setup_room(
        hass, area_id, options={CONF_OVERRIDE_WINDOWS: [WINDOW], CONF_WEATHER: WEATHER}
    )

    result = await hass.config_entries.options.async_init(entry.entry_id)

    lines = result["description_placeholders"]["discovered"].split("\n")
    assert lines[0] == f"- **Contacts de fenêtre** (override) : `{WINDOW}` (living room window)"
    assert lines[2] == f"- **Climatisation** (auto) : `{CLIMATE}` (living room)"
    assert lines[4] == "- **Capteur de pluie** : aucun"
    assert lines[5] == f"- **Météo** : `{WEATHER}`"
    # Nothing excluded: no line for it.
    assert len(lines) == 6


async def test_room_options_recap_with_the_climate_as_probe(
    hass: HomeAssistant, area_id: str
) -> None:
    add_entity(hass, WINDOW, "off", area_id=area_id, device_class="window")
    add_entity(hass, CLIMATE, "off", area_id=area_id, attributes=AC_ATTRS)
    entry = await setup_room(hass, area_id)

    result = await hass.config_entries.options.async_init(entry.entry_id)

    lines = result["description_placeholders"]["discovered"].split("\n")
    assert lines[1] == f"- **Indoor temperature** (from climate): `{CLIMATE}` (living room)"


async def test_room_options_of_a_room_that_is_not_loaded(
    hass: HomeAssistant, area_id: str
) -> None:
    furnish(hass, area_id)
    entry = await setup_room(hass, area_id)
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()

    result = await hass.config_entries.options.async_init(entry.entry_id)

    assert result["description_placeholders"]["discovered"] == (
        "_The room is not loaded: the discovered entities cannot be shown._"
    )


async def test_room_options_prefill_the_current_values(
    hass: HomeAssistant, area_id: str
) -> None:
    furnish(hass, area_id)
    entry = await setup_room(
        hass,
        area_id,
        data={CONF_RAIN_SENSOR: RAIN},
        options={CONF_THRESHOLD: 0.8, CONF_OVERRIDE_INDOOR: INDOOR},
    )

    result = await hass.config_entries.options.async_init(entry.entry_id)

    assert _field(result, CONF_EXTERIOR_TEMP)[0].default() == OUTDOOR
    assert _field(result, CONF_THRESHOLD)[0].default() == 0.8
    assert _field(result, CONF_OPEN_DELAY)[0].default() == 60
    # Optional entities are suggested, not defaulted, so they can be cleared.
    assert _field(result, CONF_RAIN_SENSOR)[0].description == {"suggested_value": RAIN}
    assert _field(result, CONF_OVERRIDE_INDOOR)[0].description == {"suggested_value": INDOOR}
    assert _field(result, CONF_WEATHER)[0].description is None


async def test_room_options_offer_the_integrations_of_the_room(
    hass: HomeAssistant, area_id: str
) -> None:
    furnish(hass, area_id)
    add_entity(
        hass, "sensor.aquarium", "26", area_id=area_id,
        platform="redsea", device_class="temperature",
    )
    add_entity(
        hass, "sensor.delta_helper", "3", area_id=area_id,
        platform="template", device_class="temperature",
    )
    entry = await setup_room(hass, area_id)

    result = await hass.config_entries.options.async_init(entry.entry_id)

    options = _field(result, CONF_EXCLUDE_PLATFORMS)[1].config["options"]
    # The computed platforms, then what the room really holds, without duplicates.
    assert options == [*DEFAULT_EXCLUDE_PLATFORMS, "redsea", "shelly"]


async def test_room_options_are_saved(hass: HomeAssistant, area_id: str) -> None:
    furnish(hass, area_id)
    add_entity(hass, "sensor.garden_temperature", "18.0", device_class="temperature")
    entry = await setup_room(hass, area_id)
    result = await hass.config_entries.options.async_init(entry.entry_id)

    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {
            CONF_EXTERIOR_TEMP: "sensor.garden_temperature",
            CONF_RAIN_SENSOR: RAIN,
            CONF_THRESHOLD: 0.5,
            CONF_MANAGE_CLIM: True,
            CONF_WEATHER: WEATHER,
        },
    )
    await hass.async_block_till_done()

    assert result["type"] is FlowResultType.CREATE_ENTRY
    # The two live sources live in the entry data...
    assert entry.data == {
        CONF_AREA: area_id,
        CONF_EXTERIOR_TEMP: "sensor.garden_temperature",
        CONF_RAIN_SENSOR: RAIN,
    }
    # ...the rest in the options, empty lists left out.
    assert entry.options == {
        CONF_RAIN_MM_THRESHOLD: 0.0,
        CONF_DEVICE_CLASSES: DEFAULT_DEVICE_CLASSES,
        CONF_THRESHOLD: 0.5,
        CONF_OPEN_DELAY: 60,
        CONF_USE_TREND: False,
        CONF_MANAGE_CLIM: True,
        CONF_WINTER_CUT_HEAT_ONLY: False,
        CONF_RAIN_ALERT: False,
        CONF_WEATHER: WEATHER,
        CONF_WEATHER_RAIN_STATES: DEFAULT_WEATHER_RAIN_STATES,
        CONF_EXCLUDE_PLATFORMS: DEFAULT_EXCLUDE_PLATFORMS,
    }
    # The room was reloaded with them.
    coordinator = coordinator_of(hass, entry)
    assert coordinator.data["outdoor"] == 18.0
    assert coordinator._opt(CONF_THRESHOLD, None) == 0.5


async def test_room_options_can_clear_the_rain_sensor_and_overrides(
    hass: HomeAssistant, area_id: str
) -> None:
    furnish(hass, area_id)
    entry = await setup_room(
        hass,
        area_id,
        data={CONF_RAIN_SENSOR: RAIN},
        options={
            CONF_OVERRIDE_WINDOWS: [DOOR],
            CONF_OVERRIDE_INDOOR: OUTDOOR,
            CONF_OVERRIDE_CLIM: [CLIMATE],
        },
    )
    assert coordinator_of(hass, entry).windows == [DOOR]
    result = await hass.config_entries.options.async_init(entry.entry_id)

    # Every optional field emptied by the user.
    await hass.config_entries.options.async_configure(
        result["flow_id"],
        {
            CONF_EXTERIOR_TEMP: OUTDOOR,
            CONF_OVERRIDE_WINDOWS: [],
            CONF_OVERRIDE_CLIM: [],
        },
    )
    await hass.async_block_till_done()

    assert CONF_RAIN_SENSOR not in entry.data
    for key in (CONF_RAIN_SENSOR, CONF_OVERRIDE_WINDOWS, CONF_OVERRIDE_INDOOR, CONF_OVERRIDE_CLIM):
        assert key not in entry.options
    # Back to auto-discovery.
    coordinator = coordinator_of(hass, entry)
    assert coordinator.windows == [WINDOW]
    assert coordinator.indoor_sensors == [INDOOR]
    assert coordinator.discovery_summary()["rain_sensor"] is None


async def test_temperature_integrations_of_an_area(
    hass: HomeAssistant, area_id: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    other = make_area(hass, "Kitchen")
    add_entity(hass, INDOOR, "24", area_id=area_id, device_class="temperature")
    # Its class is only known to the registry: it has no state.
    add_entity(
        hass, "sensor.silent", None, area_id=area_id,
        platform="esphome", device_class="temperature",
    )
    add_entity(hass, "sensor.humidity", "50", area_id=area_id, platform="zha", device_class="humidity")
    add_entity(hass, "sensor.plain", "1", area_id=area_id, platform="mqtt")
    add_entity(hass, "climate.ac", "off", area_id=area_id, platform="airzone")
    add_entity(hass, "sensor.kitchen", "22", area_id=other, platform="netatmo", device_class="temperature")
    owner = MockConfigEntry(domain="onewire")
    owner.add_to_hass(hass)
    device = dr.async_get(hass).async_get_or_create(
        config_entry_id=owner.entry_id, identifiers={("onewire", "28-0001")}
    )
    dr.async_get(hass).async_update_device(device.id, area_id=area_id)
    add_entity(
        hass, "sensor.ds18b20", "23", platform="onewire",
        device_class="temperature", device_id=device.id,
    )

    assert _area_temp_platforms(hass, area_id) == ["esphome", "onewire", "shelly"]
    assert _area_temp_platforms(hass, "") == []

    # A device the registry no longer knows gives no area.
    monkeypatch.setattr(dr.DeviceRegistry, "async_get", lambda self, device_id: None)
    assert _area_temp_platforms(hass, area_id) == ["esphome", "shelly"]


# ── house options ────────────────────────────────────────────────────────────
HOUSE_INPUT = {
    CONF_HEATING_CLIMATES: [],
    CONF_WINTER_HEATING_MIN: 45,
    CONF_SUMMER_IDLE_DAYS: 3,
    CONF_WINTER_START_MONTH: "11",
    CONF_SUMMER_START_MONTH: "5",
    CONF_WINTER_REMINDER_INTERVAL: 20,
    CONF_WINTER_MAX_REMINDERS: 1,
}


async def test_house_options_form(hass: HomeAssistant) -> None:
    entry = await setup_house(hass, climates=[HEATER])

    result = await hass.config_entries.options.async_init(entry.entry_id)

    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "house"
    assert result["errors"] == {}
    assert _field(result, CONF_HEATING_CLIMATES)[0].default() == [HEATER]
    assert _field(result, CONF_WINTER_HEATING_MIN)[0].default() == 30
    # Months are dropdown values: text.
    assert _field(result, CONF_WINTER_START_MONTH)[0].default() == "10"
    assert _field(result, CONF_SUMMER_START_MONTH)[0].default() == "4"


async def test_house_options_are_saved(hass: HomeAssistant) -> None:
    entry = await setup_house(hass, climates=[HEATER])
    result = await hass.config_entries.options.async_init(entry.entry_id)

    result = await hass.config_entries.options.async_configure(result["flow_id"], HOUSE_INPUT)
    await hass.async_block_till_done()

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert entry.options == HOUSE_INPUT
    house = house_of(hass)
    # The emptied list wins over the climates picked at creation.
    assert house.climates == []
    assert house.heating_threshold_s == 45 * 60
    assert house.winter_start_month == 11
    assert house.summer_start_month == 5


async def test_house_options_refuse_twice_the_same_month(hass: HomeAssistant) -> None:
    entry = await setup_house(hass)
    result = await hass.config_entries.options.async_init(entry.entry_id)

    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {**HOUSE_INPUT, CONF_SUMMER_START_MONTH: "11"}
    )

    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "same_month"}
    # What was typed is kept.
    assert _field(result, CONF_WINTER_HEATING_MIN)[0].default() == 45
    assert _field(result, CONF_SUMMER_START_MONTH)[0].default() == "11"
    assert entry.options == {}

    result = await hass.config_entries.options.async_configure(result["flow_id"], HOUSE_INPUT)
    assert result["type"] is FlowResultType.CREATE_ENTRY
