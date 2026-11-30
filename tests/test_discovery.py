"""Which entities a room picks up from its area, and how overrides change it."""
from __future__ import annotations

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.window_airing.const import (
    CONF_DEVICE_CLASSES,
    CONF_EXCLUDE_ENTITIES,
    CONF_EXCLUDE_PLATFORMS,
    CONF_OVERRIDE_CLIM,
    CONF_OVERRIDE_INDOOR,
    CONF_OVERRIDE_WINDOWS,
    CONF_RAIN_SENSOR,
    CONF_WEATHER,
    DOMAIN,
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
    make_area,
    settle,
    setup_room,
)


async def test_auto_discovery_by_role(hass: HomeAssistant, area_id: str) -> None:
    furnish(hass, area_id)
    add_entity(hass, DOOR, "off", area_id=area_id, device_class="door")
    add_entity(hass, "binary_sensor.shutter", "off", area_id=area_id, device_class="opening")
    add_entity(hass, CLIMATE, "cool", area_id=area_id, attributes=AC_ATTRS)
    # Same area, but not a window contact, nor a temperature.
    add_entity(hass, "binary_sensor.motion", "off", area_id=area_id, device_class="motion")
    add_entity(hass, "sensor.humidity", "50", area_id=area_id, device_class="humidity")
    add_entity(hass, "switch.lamp", "off", area_id=area_id)
    # A motorised door has the right class, but is no contact.
    add_entity(hass, "cover.garage", "open", area_id=area_id, device_class="door")
    # Right role, wrong room.
    other = make_area(hass, "Kitchen")
    add_entity(hass, "binary_sensor.kitchen_window", "on", area_id=other, device_class="window")
    add_entity(hass, "sensor.kitchen_temperature", "30", area_id=other, device_class="temperature")

    coordinator = coordinator_of(hass, await setup_room(hass, area_id))

    assert sorted(coordinator.windows) == sorted([WINDOW, DOOR, "binary_sensor.shutter"])
    assert coordinator.indoor_sensors == [INDOOR]
    assert coordinator.climates == [CLIMATE]
    assert coordinator.sources == {
        "windows": "auto",
        "indoor_sensors": "auto",
        "climates": "auto",
    }
    assert coordinator.excluded == []


async def test_area_inherited_from_the_device(
    hass: HomeAssistant, area_id: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    furnish(hass, area_id)
    owner = MockConfigEntry(domain="shelly")
    owner.add_to_hass(hass)
    device = dr.async_get(hass).async_get_or_create(
        config_entry_id=owner.entry_id, identifiers={("shelly", "blu-door")}
    )
    dr.async_get(hass).async_update_device(device.id, area_id=area_id)
    add_entity(
        hass, "binary_sensor.blu_door", "off", device_class="door", device_id=device.id
    )

    coordinator = coordinator_of(hass, await setup_room(hass, area_id))
    assert "binary_sensor.blu_door" in coordinator.windows

    # A device the registry no longer knows gives no area.
    monkeypatch.setattr(dr.DeviceRegistry, "async_get", lambda self, device_id: None)
    coordinator._discover()
    assert "binary_sensor.blu_door" not in coordinator.windows


async def test_own_entities_are_never_discovered(hass: HomeAssistant, area_id: str) -> None:
    furnish(hass, area_id)
    entry = await setup_room(hass, area_id)
    registry = er.async_get(hass)
    # Even moved by hand into the monitored room, its own temperatures stay out.
    for own in er.async_entries_for_config_entry(registry, entry.entry_id):
        registry.async_update_entity(own.entity_id, area_id=area_id)
    await hass.async_block_till_done()

    coordinator = coordinator_of(hass, entry)
    assert coordinator.indoor_sensors == [INDOOR]
    assert all(
        registry.async_get(e).platform != DOMAIN for e in coordinator.used_entities()
    )


async def test_device_class_from_the_registry(hass: HomeAssistant, area_id: str) -> None:
    furnish(hass, area_id)
    # No state yet: the device class declared by the integration is used.
    add_entity(hass, "binary_sensor.silent", None, area_id=area_id, device_class="window")
    # A plain contact the user turned into a window.
    add_entity(hass, "binary_sensor.contact", "off", area_id=area_id)
    er.async_get(hass).async_update_entity("binary_sensor.contact", device_class="window")
    # No device class at all.
    add_entity(hass, "binary_sensor.bare", None, area_id=area_id)

    coordinator = coordinator_of(hass, await setup_room(hass, area_id))

    assert "binary_sensor.silent" in coordinator.windows
    assert "binary_sensor.contact" in coordinator.windows
    assert "binary_sensor.bare" not in coordinator.windows


async def test_unknown_entity_has_no_class_nor_platform(
    hass: HomeAssistant, area_id: str
) -> None:
    furnish(hass, area_id)
    coordinator = coordinator_of(hass, await setup_room(hass, area_id))

    assert coordinator._device_class("binary_sensor.nowhere") is None
    assert coordinator._platform_of("binary_sensor.nowhere") is None


async def test_custom_device_classes(hass: HomeAssistant, area_id: str) -> None:
    furnish(hass, area_id)
    add_entity(hass, "binary_sensor.garage", "off", area_id=area_id, device_class="garage_door")

    coordinator = coordinator_of(
        hass, await setup_room(hass, area_id, options={CONF_DEVICE_CLASSES: ["garage_door"]})
    )

    assert coordinator.windows == ["binary_sensor.garage"]


async def test_computed_temperatures_are_excluded(hass: HomeAssistant, area_id: str) -> None:
    furnish(hass, area_id)
    add_entity(
        hass, "sensor.delta_helper", "3", area_id=area_id,
        platform="template", device_class="temperature",
    )

    coordinator = coordinator_of(hass, await setup_room(hass, area_id))

    assert coordinator.indoor_sensors == [INDOOR]
    assert coordinator.excluded == [
        {
            "entity_id": "sensor.delta_helper",
            "reason": "excluded_platform",
            "platform": "template",
        }
    ]


async def test_excluded_platforms_are_configurable(hass: HomeAssistant, area_id: str) -> None:
    furnish(hass, area_id)
    add_entity(
        hass, "sensor.delta_helper", "3", area_id=area_id,
        platform="template", device_class="temperature",
    )

    coordinator = coordinator_of(
        hass, await setup_room(hass, area_id, options={CONF_EXCLUDE_PLATFORMS: ["shelly"]})
    )

    assert coordinator.indoor_sensors == ["sensor.delta_helper"]
    assert [x["entity_id"] for x in coordinator.excluded] == [INDOOR]


async def test_excluded_entities_leave_every_role(hass: HomeAssistant, area_id: str) -> None:
    furnish(hass, area_id)
    add_entity(hass, DOOR, "off", area_id=area_id, device_class="door")
    add_entity(hass, CLIMATE, "cool", area_id=area_id, attributes=AC_ATTRS)
    add_entity(hass, "sensor.aquarium", "26", area_id=area_id, device_class="temperature")

    coordinator = coordinator_of(
        hass,
        await setup_room(
            hass,
            area_id,
            options={CONF_EXCLUDE_ENTITIES: [DOOR, CLIMATE, "sensor.aquarium"]},
        ),
    )

    assert coordinator.windows == [WINDOW]
    assert coordinator.indoor_sensors == [INDOOR]
    assert coordinator.climates == []
    assert sorted(x["entity_id"] for x in coordinator.excluded) == sorted(
        [DOOR, CLIMATE, "sensor.aquarium"]
    )
    assert {x["reason"] for x in coordinator.excluded} == {"excluded_entity"}
    assert {x["platform"] for x in coordinator.excluded} == {"shelly"}


async def test_overrides_replace_discovery(hass: HomeAssistant, area_id: str) -> None:
    furnish(hass, area_id)
    add_entity(hass, CLIMATE, "cool", area_id=area_id, attributes=AC_ATTRS)
    hass.states.async_set("input_boolean.fake_window", "off")
    hass.states.async_set("sensor.hall_temperature", "21")
    hass.states.async_set("climate.hall", "off")

    coordinator = coordinator_of(
        hass,
        await setup_room(
            hass,
            area_id,
            options={
                CONF_OVERRIDE_WINDOWS: ["input_boolean.fake_window"],
                CONF_OVERRIDE_INDOOR: "sensor.hall_temperature",
                CONF_OVERRIDE_CLIM: ["climate.hall"],
            },
        ),
    )

    assert coordinator.windows == ["input_boolean.fake_window"]
    assert coordinator.indoor_sensors == ["sensor.hall_temperature"]
    assert coordinator.climates == ["climate.hall"]
    assert coordinator.sources == {
        "windows": "override",
        "indoor_sensors": "override",
        "climates": "override",
    }


async def test_climate_stands_in_for_a_missing_probe(hass: HomeAssistant, area_id: str) -> None:
    add_entity(hass, WINDOW, "off", area_id=area_id, device_class="window")
    add_entity(hass, OUTDOOR, "20.0", device_class="temperature")
    add_entity(hass, CLIMATE, "off", area_id=area_id, attributes=AC_ATTRS)

    entry = await setup_room(hass, area_id)
    coordinator = coordinator_of(hass, entry)

    assert coordinator.indoor_sensors == [CLIMATE]
    assert coordinator.sources["indoor_sensors"] == "climate"
    # Its built-in probe gives the room temperature, even while it is off.
    assert coordinator.data["indoor"] == 24.0
    assert coordinator.data["delta"] == 4.0


async def test_summary_and_used_entities(hass: HomeAssistant, area_id: str) -> None:
    add_entity(hass, WINDOW, "off", area_id=area_id, device_class="window")
    add_entity(hass, OUTDOOR, "20.0", device_class="temperature")
    add_entity(hass, CLIMATE, "off", area_id=area_id, attributes=AC_ATTRS)
    add_entity(
        hass, "sensor.delta_helper", "3", area_id=area_id,
        platform="template", device_class="temperature",
    )

    coordinator = coordinator_of(
        hass,
        await setup_room(
            hass, area_id, data={CONF_RAIN_SENSOR: RAIN}, options={CONF_WEATHER: WEATHER}
        ),
    )

    assert coordinator.discovery_summary() == {
        "windows": [WINDOW],
        "windows_source": "auto",
        "indoor_sensors": [CLIMATE],
        "indoor_sensors_source": "climate",
        "climates": [CLIMATE],
        "climates_source": "auto",
        "exterior_temp": OUTDOOR,
        "rain_sensor": RAIN,
        "weather": WEATHER,
        "excluded": [
            {
                "entity_id": "sensor.delta_helper",
                "reason": "excluded_platform",
                "platform": "template",
            }
        ],
    }
    # The climate has two roles but counts once.
    assert coordinator.used_entities() == [WINDOW, CLIMATE, OUTDOOR, RAIN, WEATHER]


async def test_used_entities_without_optional_sources(
    hass: HomeAssistant, area_id: str
) -> None:
    furnish(hass, area_id)
    coordinator = coordinator_of(hass, await setup_room(hass, area_id))

    assert coordinator.used_entities() == [WINDOW, INDOOR, OUTDOOR]


async def test_a_window_added_later_is_picked_up(
    hass: HomeAssistant, area_id: str, freezer
) -> None:
    furnish(hass, area_id)
    entry = await setup_room(hass, area_id)
    coordinator = coordinator_of(hass, entry)
    assert coordinator.windows == [WINDOW]

    add_entity(hass, DOOR, "off", area_id=area_id, device_class="door")
    await hass.async_block_till_done()
    assert sorted(coordinator.windows) == sorted([WINDOW, DOOR])

    # And it is now listened to: opening it refreshes the room.
    await settle(hass, freezer)
    hass.states.async_set(DOOR, "on", {"device_class": "door"})
    await hass.async_block_till_done()
    assert coordinator.data["open_ids"] == [DOOR]


async def test_a_registry_change_refreshes_the_room(
    hass: HomeAssistant, area_id: str, freezer
) -> None:
    furnish(hass, area_id)
    add_entity(hass, DOOR, "on", device_class="door")
    entry = await setup_room(hass, area_id)
    await settle(hass, freezer)
    assert coordinator_of(hass, entry).data["open_count"] == 0

    # An open door moved into the room is counted without waiting.
    er.async_get(hass).async_update_entity(DOOR, area_id=area_id)
    await hass.async_block_till_done()

    assert coordinator_of(hass, entry).data["open_ids"] == [DOOR]


async def test_a_window_whose_device_joins_the_room_is_picked_up(
    hass: HomeAssistant, area_id: str, freezer
) -> None:
    furnish(hass, area_id)
    owner = MockConfigEntry(domain="shelly")
    owner.add_to_hass(hass)
    device = dr.async_get(hass).async_get_or_create(
        config_entry_id=owner.entry_id, identifiers={("shelly", "blu-door")}
    )
    # Paired and open, but its device has no room yet.
    add_entity(
        hass, "binary_sensor.blu_door", "on", device_class="door", device_id=device.id
    )
    entry = await setup_room(hass, area_id)
    coordinator = coordinator_of(hass, entry)
    await settle(hass, freezer)
    assert coordinator.windows == [WINDOW]

    # The usual way to place a contact: its device is assigned to the room.
    dr.async_get(hass).async_update_device(device.id, area_id=area_id)
    await hass.async_block_till_done()

    assert sorted(coordinator.windows) == sorted([WINDOW, "binary_sensor.blu_door"])
    assert coordinator.data["open_ids"] == ["binary_sensor.blu_door"]

    # And the other way round.
    await settle(hass, freezer)
    dr.async_get(hass).async_update_device(device.id, area_id=make_area(hass, "Kitchen"))
    await hass.async_block_till_done()

    assert coordinator.windows == [WINDOW]
    assert coordinator.data["open_count"] == 0


async def test_room_name_survives_a_deleted_area(hass: HomeAssistant, area_id: str) -> None:
    furnish(hass, area_id)
    coordinator = coordinator_of(hass, await setup_room(hass, area_id))
    assert coordinator.area_name == "Living room"
    assert coordinator.device_info["name"] == "Living room"

    ar.async_get(hass).async_delete(area_id)
    await hass.async_block_till_done()

    assert coordinator.area_name == area_id
    assert coordinator.device_info["name"] == area_id
