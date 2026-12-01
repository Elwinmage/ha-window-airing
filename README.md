<p align="center">
  <img src="custom_components/window_airing/brand/icon.png" alt="Window Airing" width="128">
</p>

# Window Airing
> <a href="https://elwinmage.github.io/elwintech/en/"><img src="https://raw.githubusercontent.com/Elwinmage/elwintech/main/assets/icones/ha-house-view-component.webp" height="24" align="absmiddle" alt="ElwinTech" /></a> Part of [**ElwinTech**](https://elwinmage.github.io/elwintech/en/) — the whole house in Home Assistant, with its animated 3D view: building, water, aquarium, maintenance and infrastructure.

[![GH-release](https://img.shields.io/github/v/release/Elwinmage/ha-window-airing.svg?style=flat-square&include_prereleases)](https://github.com/Elwinmage/ha-window-airing/releases)
[![GH-last-commit](https://img.shields.io/github/last-commit/Elwinmage/ha-window-airing.svg?style=flat-square)](https://github.com/Elwinmage/ha-window-airing/commits/main)
[![Tests](https://img.shields.io/github/actions/workflow/status/Elwinmage/ha-window-airing/tests.yml?branch=main&style=flat-square&label=tests)](https://github.com/Elwinmage/ha-window-airing/actions/workflows/tests.yml)
[![Validate](https://img.shields.io/github/actions/workflow/status/Elwinmage/ha-window-airing/validate.yml?branch=main&style=flat-square&label=hassfest%20%2B%20HACS)](https://github.com/Elwinmage/ha-window-airing/actions/workflows/validate.yml)
[![Marketplace Badge](https://img.shields.io/badge/Marketplace-Custom-41BDF5.svg?style=flat-square)](https://github.com/Elwinmage/ha-window-airing)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg?style=flat-square)](https://opensource.org/licenses/MIT)

**Supported languages:**
[<img src="https://flagcdn.com/48x36/fr.png" width="24" height="18" alt="Français" />](doc/fr/README.fr.md)
[<img src="https://flagcdn.com/48x36/gb.png" width="24" height="18" alt="English" />](README.md)
[<img src="https://flagcdn.com/48x36/es.png" width="24" height="18" alt="Español" />](doc/es/README.es.md)
[<img src="https://flagcdn.com/48x36/de.png" width="24" height="18" alt="Deutsch" />](doc/de/README.de.md)
[<img src="https://flagcdn.com/48x36/pl.png" width="24" height="18" alt="Polski" />](doc/pl/README.pl.md)
[<img src="https://flagcdn.com/48x36/pt.png" width="24" height="18" alt="Português" />](doc/pt/README.pt.md)
[<img src="https://flagcdn.com/48x36/it.png" width="24" height="18" alt="Italiano" />](doc/it/README.it.md)
[<img src="https://flagcdn.com/48x36/nl.png" width="24" height="18" alt="Nederlands" />](doc/nl/README.nl.md)

Home Assistant integration that watches a **room** and tells you when it is no
longer useful to keep a window open — plus optional climate cut-off, a rain
alert and a winter mode driven by a maximum open time. Everything is discovered from the room; you only pick the area and
the shared outdoor temperature source (a sensor, or a `weather` entity such
as Met.no when there is no outdoor probe).

## Architecture

The integration does the **mechanism**, a bundled blueprint does the
**notification policy**:

- **Integration** (`custom_components/window_airing/`)
  - Discovers, per configured area: window contacts (by `device_class`),
    temperature sensors (averaged, falling back to the climate's
    `current_temperature`) and `climate` entities.
  - Computes the indoor/outdoor delta and an indoor temperature **trend**
    (replaces the manual Derivative helper).
  - Keeps its own **persisted state** (alert-sent, clim-memorised) — no
    `input_boolean` helpers to create.
  - **Acts** on the climate (turn off when open long enough, restore on close).
  - **Signals** via `window_airing_alert` events (`type: airing | rain | season`),
    de-duplicated on the edge.
  - Exposes entities: delta sensor, indoor-average sensor, and binary sensors
    *airing no longer useful*, *open while raining*, *temperature rising*. The two
    alert sensors say **which windows** they are about (see *Which window?*).
  - Lists the entities each room relies on (see *Monitored entities* below).
- **Notification blueprint** (bundled, appears under "Window Airing")
  - Listens to the events and routes them to your `notify.*` service, with
    optional quiet hours. One instance for the whole home.

This split keeps user policy (who/how/when to notify) out of the integration.

## Install

1. HACS → custom repository → this repo, type *Integration*. Install, restart.
   This button opens the repository directly: [![Open your Home Assistant instance and open a repository inside the Home Assistant Community Store.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=Elwinmage&repository=ha-window-airing&category=integration)
2. Settings → Devices & services → **Add integration** → *Window Airing*.
   Pick a room + the outdoor sensor. Repeat per room.
3. Tune each room in the integration's **Configure** (options): threshold,
   open delay, trend, climate, rain, and overrides.
4. Optional: **Add integration** → *Window Airing* → *The house (winter mode)*
   to get the winter mode (see *Winter mode* below).
5. Settings → Automations → **Create from blueprint** → *Surveillance fenêtre
   — Notifications*. Set your notify service (and quiet hours).

## Winter mode

The optional **house** entry is unique and shared by all rooms. It adds a
`Winter mode` switch. Without it, rooms keep the behaviour described above.

| | Summer | Winter |
|---|---|---|
| Close alert | Temperature delta and trend, after the notify delay | Open time only, per window |
| Delay | `Notify delay` of the room | `Maximum open time in winter` of the house (10 min) |
| Reminders | None | Every 10 min, 3 at most, then silence until the window closes |
| Climates turned off | All the running ones | Those able to cool (`cool` or `heat_cool` in `hvac_modes`) |
| Quiet hours | Respected | Ignored |

In winter, **heat-only** devices stay on. Enable *Winter: also turn off
heat-only devices* in the room options for radiators without their own
open-window detection. Both seasons still need *Manage climate*. The rain alert
does not change.

### Automatic season change

Pick the climates to watch in the house entry. With none, the switch only moves
by hand. Each automatic change fires a `season` event, which the blueprint
notifies.

- **To winter**: the watched climates heated for 30 min in total during the
  day. Time is counted once when several heat together, and resets at midnight.
- **To summer**: 7 full days in a row without heating (`0` disables it).
- **Months**: automatic winter is only possible from October to March,
  automatic summer from April to September. Both start months are configurable.
  The switch works by hand all year round.
- **Manual priority**: after moving the switch by hand, no automatic change
  happens until the next day.

Heating is read from `hvac_action`. If a climate does not expose it, its `heat`
state is used instead: that is only its mode, so such a climate counts as
heating whenever it is in `heat`, and the return to summer may never trigger.

The diagnostic sensor *Heating time today* shows the counter, with
`heating_now` and `days_without_heating` as attributes. The switch has `source`
(`manual` or `auto`) and `changed_at` attributes.

## Which window? (cards and templates)

An alert is about a room, but what has to be closed is a window. Besides the
`window_airing_alert` event, which is gone once fired, the windows concerned
are kept as **state**:

| Entity | Attribute | Holds |
|---|---|---|
| *Airing no longer useful* | `windows` | contacts to close: every open window in summer, those open past the maximum time in winter |
| *Open while raining* | `windows` | open contacts while it rains |
| Room sensor (delta, marked `wa_room`) | `airing_windows`, `rain_windows` | the same two lists, next to `area_id`, `airing`, `raining` and `windows_open` |

The lists hold entity ids and are empty when the alert is off. A card that
draws the house reads the room sensors alone: the
[House View](https://github.com/Elwinmage/ha-house-view-component) card makes
the window concerned flash red, with an open-window or a rain pictogram over it.

<p align="center">
  <img src="doc/images/anim-aeration.webp" alt="In the House View card, a window left open flashes red under a pictogram" width="440">
</p>

*House View card, demonstration data.*

## Monitored entities

Each room shows which entities it actually uses, in two places fed by the same
discovery result:

- **Diagnostic sensor** *Monitored entities* (e.g. `sensor.<room>_monitored_entities`) — state = number of
  distinct entities used; attributes `windows`, `indoor_sensors`, `climates`
  (each with a `*_source`: `auto` or `override`), `exterior_temp`,
  `rain_sensor`, `weather`, and `excluded` (area entities dropped by
  discovery, with reason `excluded_entity` or `excluded_platform`). These
  attributes are not recorded in history.
- **Options form** (*Configure*) — a read-only recap at the top of the form.
  It reflects the saved configuration; save to see the effect of a change.

## Notes / to validate

- **Shelly BLU DoorWindow** `device_class`: check it in Developer tools →
  States. Adjust the "device_class" option if it is not window/door/opening.
- If a room has an irrelevant temperature sensor, use the indoor override
  (a temperature sensor or a `climate` entity).
- **No indoor probe?** When discovery finds no temperature sensor in the room,
  the climate's `current_temperature` is used instead (source shown as
  *from climate*). It is measured at the unit, so it can be biased.
- **No outdoor probe?** Pick a `weather` entity (e.g. Met.no) as the outdoor
  source: its current `temperature` attribute is used. It refreshes at the
  provider's pace (about hourly for Met.no) and is a regional estimate, so the
  delta is coarser than with a real probe — consider a slightly higher
  threshold.
- The `open_delay` gates the climate cut-off; notifications use the *Notify
  delay* entity, or the maximum open time in winter.
- Opening times are kept across restarts and sensor dropouts: an unavailable
  contact does not restart the delays.
- Rain uses the rain `binary_sensor` and/or the `weather` entity's current
  state. Forecast look-ahead (`weather.get_forecasts`) is a possible addition.

## Tests

The integration is tested in a real Home Assistant test instance
(`pytest-homeassistant-custom-component`); 100 % line and branch coverage is
required.

```bash
pip install -r requirements-test.txt
pytest                # terminal report, reports/coverage.xml, reports/htmlcov/
pre-commit install    # runs the same checks before each commit
```
