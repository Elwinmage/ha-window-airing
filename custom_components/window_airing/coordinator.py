"""Coordinator: discovery, trend, state memory, clim control, event firing."""
from __future__ import annotations

import logging
import time
from collections import deque
from datetime import datetime, timedelta

from homeassistant.config_entries import ConfigEntry, ConfigEntryState
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.helpers import (
    area_registry as ar,
    device_registry as dr,
    entity_registry as er,
)
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.event import (
    async_track_state_change_event,
    async_track_time_interval,
)
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator
from homeassistant.util import dt as dt_util

from .const import (
    ALERT_AIRING,
    ALERT_RAIN,
    CLIMATE_OFF_STATES,
    CLIMATE_RESTORE_ATTRS,
    CONF_AREA,
    CONF_DEVICE_CLASSES,
    CONF_EXCLUDE_ENTITIES,
    CONF_EXCLUDE_PLATFORMS,
    CONF_EXTERIOR_TEMP,
    CONF_MANAGE_CLIM,
    CONF_OPEN_DELAY,
    CONF_OVERRIDE_CLIM,
    CONF_OVERRIDE_INDOOR,
    CONF_OVERRIDE_WINDOWS,
    CONF_RAIN_ALERT,
    CONF_RAIN_MM_THRESHOLD,
    CONF_RAIN_SENSOR,
    CONF_THRESHOLD,
    CONF_USE_TREND,
    CONF_WEATHER,
    CONF_WEATHER_RAIN_STATES,
    CONF_WINTER_CUT_HEAT_ONLY,
    COOLING_MODES,
    DATA_HOUSE,
    DEFAULT_DEVICE_CLASSES,
    DEFAULT_EXCLUDE_PLATFORMS,
    DEFAULT_NOTIFY_DELAY,
    DEFAULT_OPEN_DELAY,
    DEFAULT_RAIN_MM_THRESHOLD,
    DEFAULT_THRESHOLD,
    DEFAULT_WEATHER_RAIN_STATES,
    DOMAIN,
    EVENT_ALERT,
    REASON_MAX_DURATION,
    SIGNAL_SEASON,
    STARTUP_GRACE,
    STORAGE_VERSION,
    TREND_MIN_SAMPLES,
    TREND_RISING_SLOPE,
    TREND_WINDOW,
    UPDATE_INTERVAL,
    is_house_entry,
)

_LOGGER = logging.getLogger(__name__)


class WindowAiringCoordinator(DataUpdateCoordinator):
    """Per-room coordinator."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        super().__init__(
            hass,
            _LOGGER,
            name=f"{DOMAIN}_{entry.entry_id}",
            update_interval=timedelta(seconds=UPDATE_INTERVAL),
        )
        self.entry = entry
        self._store: Store = Store(hass, STORAGE_VERSION, f"{DOMAIN}_{entry.entry_id}")

        # Discovered entity_ids.
        self.windows: list[str] = []
        self.indoor_sensors: list[str] = []
        self.climates: list[str] = []
        # How each category was resolved: "auto" (area discovery) or "override".
        self.sources: dict[str, str] = {
            "windows": "auto",
            "indoor_sensors": "auto",
            "climates": "auto",
        }
        # Entities of the area that discovery dropped, with the reason:
        # [{"entity_id": ..., "reason": "excluded_entity" | "excluded_platform",
        #   "platform": ...}].
        self.excluded: list[dict] = []

        # Persisted state memory (replaces the old input_booleans).
        self._airing_sent = False
        self._rain_sent = False
        self._clim_memorized = False
        # Per-climate snapshot taken before turning it off, restored on close:
        # {entity_id: {"hvac_mode": ..., "temperature": ..., ...}}.
        self._clim_saved: dict[str, dict] = {}
        # When each window opened, kept across restarts and "unavailable" gaps,
        # which reset the state's `last_changed`.
        self._open_since: dict[str, datetime] = {}
        # Winter alerts per window: {entity_id: {"count": n, "last": iso}}.
        # An entry is dropped when its window closes, which rearms that window.
        self._winter_alerts: dict[str, dict] = {}

        # Monotonic time of setup: during STARTUP_GRACE, no action is taken
        # while window states are not yet known (HA reboot).
        self._setup_ts = time.monotonic()

        # Live notify delay (seconds), driven by the per-room `number` entity,
        # which restores its own stored value on start.
        self.notify_delay_s = DEFAULT_NOTIFY_DELAY

        # Trend samples: (monotonic_ts, indoor_avg_temp).
        self._trend: deque[tuple[float, float]] = deque()

        self._unsub_state = None
        self._unsub_registry = None
        self._unsub_devices = None
        self._unsub_interval = None
        self._unsub_season = None

    # ── config helpers ───────────────────────────────────────────────────────
    @property
    def _cfg(self) -> dict:
        """Merged config: options override data."""
        return {**self.entry.data, **self.entry.options}

    @property
    def area_id(self) -> str:
        return self.entry.data[CONF_AREA]

    @property
    def area_name(self) -> str:
        area = ar.async_get(self.hass).async_get_area(self.area_id)
        return area.name if area else self.area_id

    def _opt(self, key, default):
        return self._cfg.get(key, default)

    # ── season (owned by the house entry) ────────────────────────────────────
    @property
    def _house(self):
        return self.hass.data.get(DOMAIN, {}).get(DATA_HOUSE)

    @property
    def winter(self) -> bool:
        """Without a house entry a room simply stays in summer behaviour."""
        house = self._house
        return bool(house and house.winter)

    def _season_known(self) -> bool:
        """False while an existing house entry is not loaded yet.

        Rooms and house load independently: evaluating before it is up would
        apply the summer rules in winter (at boot or during a house reload).
        """
        if self._house is not None:
            return True
        for entry in self.hass.config_entries.async_entries(DOMAIN):
            if is_house_entry(entry) and not entry.disabled_by:
                return entry.state in (
                    ConfigEntryState.SETUP_ERROR,
                    ConfigEntryState.MIGRATION_ERROR,
                    ConfigEntryState.FAILED_UNLOAD,
                )
        return True

    @property
    def device_info(self) -> dr.DeviceInfo:
        """One device per room; its name prefixes every entity name.

        NOTE: this device is intentionally NOT placed in the monitored area,
        otherwise its own temperature sensors would be picked up by discovery.
        """
        area = ar.async_get(self.hass).async_get_area(self.area_id)
        return dr.DeviceInfo(
            identifiers={(DOMAIN, self.entry.entry_id)},
            name=area.name if area else self.area_id,
            manufacturer="Window Airing",
            model="Room airing monitor",
        )

    # ── lifecycle ────────────────────────────────────────────────────────────
    async def async_setup(self) -> None:
        """Load persisted memory, discover entities, subscribe to changes."""
        stored = await self._store.async_load()
        if stored:
            self._airing_sent = stored.get("airing_sent", False)
            self._rain_sent = stored.get("rain_sent", False)
            self._clim_memorized = stored.get("clim_memorized", False)
            self._clim_saved = stored.get("clim_saved", {}) or {}
            self._winter_alerts = stored.get("winter_alerts", {}) or {}
            for entity_id, raw in (stored.get("open_since") or {}).items():
                if since := dt_util.parse_datetime(raw):
                    self._open_since[entity_id] = since

        self._discover()
        self._subscribe()

        # Re-discover when the entity registry changes (entities added/moved
        # between areas, device_class edited...). Cheap and keeps us honest.
        self._unsub_registry = self.hass.bus.async_listen(
            er.EVENT_ENTITY_REGISTRY_UPDATED, self._handle_registry_update
        )
        # An entity usually gets its area from its device: moving the device
        # to another room only shows in the device registry.
        self._unsub_devices = self.hass.bus.async_listen(
            dr.EVENT_DEVICE_REGISTRY_UPDATED, self._handle_registry_update
        )
        self._unsub_interval = async_track_time_interval(
            self.hass, self._handle_interval, timedelta(seconds=UPDATE_INTERVAL)
        )
        self._unsub_season = async_dispatcher_connect(
            self.hass, SIGNAL_SEASON, self._handle_season
        )

    async def async_shutdown(self) -> None:
        # Runs twice on unload (here and from the coordinator's own entry hook).
        for attr in (
            "_unsub_state",
            "_unsub_registry",
            "_unsub_devices",
            "_unsub_interval",
            "_unsub_season",
        ):
            if unsub := getattr(self, attr):
                setattr(self, attr, None)
                unsub()
        await super().async_shutdown()

    async def _persist(self) -> None:
        await self._store.async_save(
            {
                "airing_sent": self._airing_sent,
                "rain_sent": self._rain_sent,
                "clim_memorized": self._clim_memorized,
                "clim_saved": self._clim_saved,
                "open_since": {
                    e: since.isoformat() for e, since in self._open_since.items()
                },
                "winter_alerts": self._winter_alerts,
            }
        )

    # ── discovery ────────────────────────────────────────────────────────────
    def _entities_in_area(self) -> list[str]:
        """Entity ids whose (own or device) area matches this room."""
        ent_reg = er.async_get(self.hass)
        dev_reg = dr.async_get(self.hass)
        result: list[str] = []
        for entity in ent_reg.entities.values():
            # Never discover our own calculated entities (their delta/indoor
            # sensors carry device_class temperature and would loop).
            if entity.platform == DOMAIN:
                continue
            area = entity.area_id
            if area is None and entity.device_id:
                device = dev_reg.async_get(entity.device_id)
                area = device.area_id if device else None
            if area == self.area_id:
                result.append(entity.entity_id)
        return result

    def _device_class(self, entity_id: str) -> str | None:
        """Prefer the live state device_class, fall back to the registry."""
        state = self.hass.states.get(entity_id)
        if state and state.attributes.get("device_class"):
            return state.attributes["device_class"]
        entry = er.async_get(self.hass).async_get(entity_id)
        if entry:
            return entry.device_class or entry.original_device_class
        return None

    def _platform_of(self, entity_id: str) -> str | None:
        """Source integration of an entity (e.g. 'shelly', 'template')."""
        entry = er.async_get(self.hass).async_get(entity_id)
        return entry.platform if entry else None

    @callback
    def _discover(self) -> None:
        override_w = self._opt(CONF_OVERRIDE_WINDOWS, [])
        override_i = self._opt(CONF_OVERRIDE_INDOOR, None)
        override_c = self._opt(CONF_OVERRIDE_CLIM, [])
        dcs = self._opt(CONF_DEVICE_CLASSES, DEFAULT_DEVICE_CLASSES)
        exclude_platforms = set(
            self._opt(CONF_EXCLUDE_PLATFORMS, DEFAULT_EXCLUDE_PLATFORMS)
        )
        exclude_entities = set(self._opt(CONF_EXCLUDE_ENTITIES, []))

        in_area = self._entities_in_area()
        excluded: list[dict] = []

        # Explicit exclusions drop out of every category up front.
        entities = []
        for e in in_area:
            if e in exclude_entities:
                excluded.append(
                    {
                        "entity_id": e,
                        "reason": "excluded_entity",
                        "platform": self._platform_of(e),
                    }
                )
            else:
                entities.append(e)

        if override_w:
            self.sources["windows"] = "override"
            self.windows = list(override_w)
        else:
            self.sources["windows"] = "auto"
            self.windows = [
                e
                for e in entities
                if e.startswith("binary_sensor.")
                and self._device_class(e) in dcs
            ]

        if override_i:
            self.sources["indoor_sensors"] = "override"
            self.indoor_sensors = [override_i]
        else:
            self.sources["indoor_sensors"] = "auto"
            # Keep physical temperature sensors only: computed/aggregate
            # platforms (template deltas, derivatives, statistics...) are
            # dropped even though they carry device_class temperature.
            self.indoor_sensors = []
            for e in entities:
                if not e.startswith("sensor.") or self._device_class(e) != "temperature":
                    continue
                platform = self._platform_of(e)
                if platform in exclude_platforms:
                    excluded.append(
                        {
                            "entity_id": e,
                            "reason": "excluded_platform",
                            "platform": platform,
                        }
                    )
                else:
                    self.indoor_sensors.append(e)

        if override_c:
            self.sources["climates"] = "override"
            self.climates = list(override_c)
        else:
            self.sources["climates"] = "auto"
            self.climates = [e for e in entities if e.startswith("climate.")]

        # Fallback: no physical indoor probe in the room → use the climate's
        # own `current_temperature` (its built-in sensor). Biased towards the
        # unit's location, but far better than no delta at all.
        if not self.indoor_sensors and self.climates:
            self.sources["indoor_sensors"] = "climate"
            self.indoor_sensors = list(self.climates)

        self.excluded = excluded

        _LOGGER.debug(
            "%s discovery: windows=%s indoor=%s clim=%s",
            self.name, self.windows, self.indoor_sensors, self.climates,
        )

    def discovery_summary(self) -> dict:
        """Every entity this room uses, grouped by role.

        Single source of truth for the `sources` diagnostic sensor and the
        read-only recap shown at the top of the options form.
        """
        cfg = self._cfg
        return {
            "windows": list(self.windows),
            "windows_source": self.sources["windows"],
            "indoor_sensors": list(self.indoor_sensors),
            "indoor_sensors_source": self.sources["indoor_sensors"],
            "climates": list(self.climates),
            "climates_source": self.sources["climates"],
            "exterior_temp": cfg.get(CONF_EXTERIOR_TEMP),
            "rain_sensor": cfg.get(CONF_RAIN_SENSOR),
            "weather": cfg.get(CONF_WEATHER),
            "excluded": [dict(x) for x in self.excluded],
        }

    def used_entities(self) -> list[str]:
        """Flat, de-duplicated list of the entity ids this room relies on."""
        s = self.discovery_summary()
        ids = [*s["windows"], *s["indoor_sensors"], *s["climates"]]
        ids += [e for e in (s["exterior_temp"], s["rain_sensor"], s["weather"]) if e]
        return list(dict.fromkeys(ids))

    # ── subscriptions ────────────────────────────────────────────────────────
    @callback
    def _subscribe(self) -> None:
        if self._unsub_state:
            self._unsub_state()
        tracked = set(self.windows) | set(self.indoor_sensors)
        rain_sensor = self._opt(CONF_RAIN_SENSOR, None)
        weather = self._opt(CONF_WEATHER, None)
        if rain_sensor:
            tracked.add(rain_sensor)
        if weather:
            tracked.add(weather)
        tracked.add(self.entry.data[CONF_EXTERIOR_TEMP])
        if tracked:  # pragma: no branch - never empty, the outdoor source is in it
            self._unsub_state = async_track_state_change_event(
                self.hass, list(tracked), self._handle_state_event
            )

    @callback
    def _handle_registry_update(self, event: Event) -> None:
        self._discover()
        self._subscribe()
        self.hass.async_create_task(self.async_request_refresh())

    @callback
    def _handle_state_event(self, event: Event) -> None:
        self.hass.async_create_task(self.async_request_refresh())

    @callback
    def _handle_interval(self, _now) -> None:
        self.hass.async_create_task(self.async_request_refresh())

    @callback
    def _handle_season(self) -> None:
        self.hass.async_create_task(self.async_request_refresh())

    # ── temperature & trend ──────────────────────────────────────────────────
    def _indoor_avg(self) -> float | None:
        vals: list[float] = []
        for e in self.indoor_sensors:
            state = self.hass.states.get(e)
            if state is None or state.state in ("unavailable", "unknown"):
                continue
            # A climate entity reports the room temperature as an attribute,
            # even while it is off; a sensor reports it as its state.
            raw = (
                state.attributes.get("current_temperature")
                if e.startswith("climate.")
                else state.state
            )
            try:
                vals.append(float(raw))
            except (ValueError, TypeError):
                continue
        return round(sum(vals) / len(vals), 2) if vals else None

    def _sample_trend(self, indoor: float | None) -> None:
        if indoor is None:
            return
        now = time.monotonic()
        self._trend.append((now, indoor))
        cutoff = now - TREND_WINDOW
        while self._trend and self._trend[0][0] < cutoff:
            self._trend.popleft()

    def _trend_rising(self) -> bool:
        """Least-squares slope over the sample window (°C/s)."""
        if len(self._trend) < TREND_MIN_SAMPLES:
            return False
        n = len(self._trend)
        t0 = self._trend[0][0]
        xs = [t - t0 for t, _ in self._trend]
        ys = [v for _, v in self._trend]
        mx = sum(xs) / n
        my = sum(ys) / n
        denom = sum((x - mx) ** 2 for x in xs)
        if denom == 0:
            return False
        slope = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / denom
        return slope > TREND_RISING_SLOPE

    # ── outdoor temperature ──────────────────────────────────────────────────
    def _outdoor_temp(self) -> float | None:
        """Outdoor temperature from a temperature sensor or a weather entity.

        A `weather.*` entity (e.g. Met.no) is read from its current
        `temperature` attribute, so a home without an outdoor probe can still
        compute the delta. Its value is the provider's current/now-cast
        temperature and refreshes at the provider's pace (hourly for Met.no).
        """
        entity_id = self.entry.data[CONF_EXTERIOR_TEMP]
        state = self.hass.states.get(entity_id)
        if state is None or state.state in ("unavailable", "unknown"):
            return None
        raw = (
            state.attributes.get("temperature")
            if entity_id.startswith("weather.")
            else state.state
        )
        try:
            return float(raw)
        except (ValueError, TypeError):
            return None

    # ── rain detection ───────────────────────────────────────────────────────
    def _is_raining(self) -> bool:
        rain_sensor = self._opt(CONF_RAIN_SENSOR, None)
        if rain_sensor:
            state = self.hass.states.get(rain_sensor)
            if state is not None:
                if rain_sensor.startswith("binary_sensor."):
                    if state.state == "on":
                        return True
                else:
                    # Numeric sensor in mm: raining above the configured threshold.
                    try:
                        threshold = float(
                            self._opt(
                                CONF_RAIN_MM_THRESHOLD, DEFAULT_RAIN_MM_THRESHOLD
                            )
                        )
                        if float(state.state) > threshold:
                            return True
                    except (ValueError, TypeError):
                        pass
        weather = self._opt(CONF_WEATHER, None)
        if weather:
            states = self._opt(CONF_WEATHER_RAIN_STATES, DEFAULT_WEATHER_RAIN_STATES)
            wstate = self.hass.states.get(weather)
            if wstate and wstate.state in states:
                return True
        return False

    # ── window state ─────────────────────────────────────────────────────────
    def _open_windows(self) -> list[str]:
        return [
            e for e in self.windows if self.hass.states.is_state(e, "on")
        ]

    def _track_open_since(self) -> bool:
        """Maintain the opening time of each window; True if it changed.

        A window keeps its time until it is seen closed: an unavailable sensor
        or a restart says nothing about the window itself. `last_changed` is
        only used the first time an open window is seen.
        """
        changed = False
        for e in list(self._open_since):
            if e not in self.windows:
                del self._open_since[e]
                changed = True
        for e in self.windows:
            state = self.hass.states.get(e)
            if state is None:
                continue
            if state.state == "on" and e not in self._open_since:
                self._open_since[e] = state.last_changed
                changed = True
            elif state.state == "off" and e in self._open_since:
                del self._open_since[e]
                changed = True
        return changed

    def _opened_for(self, delay_s: int) -> list[str]:
        """Open windows that have been open continuously for delay_s."""
        threshold = dt_util.utcnow() - timedelta(seconds=delay_s)
        return [
            e
            for e in self._open_windows()
            if e in self._open_since and self._open_since[e] <= threshold
        ]

    def _open_delayed(self, delay_s: int) -> bool:
        """True if at least one window has been open continuously for delay_s."""
        return bool(self._opened_for(delay_s))

    def _names_of(self, entity_ids: list[str]) -> list[str]:
        names = []
        for e in entity_ids:
            state = self.hass.states.get(e)
            names.append(state.name if state else e)
        return names

    def _open_names(self) -> list[str]:
        return self._names_of(self._open_windows())

    def alert_windows(self, alert_type: str) -> list[str]:
        """Entity ids of the windows an active alert is about, [] when none.

        Airing: every open window in summer, only the overdue ones in winter.
        Rain: every open window. The `window_airing_alert` event carries the
        same ids, but an event is gone once fired: this is state, so a card
        that draws the house still knows which window to point at after a
        reload, or when it was not listening at the time.
        """
        data = self.data or {}
        if alert_type == ALERT_RAIN:
            in_rain = data.get("open_count", 0) > 0 and data.get("raining")
            return list(data.get("open_ids", [])) if in_rain else []
        if not data.get("airing_reasons"):
            return []
        return list(data["overdue_ids"] if data.get("winter") else data["open_ids"])

    def _states_ready(self) -> bool:
        """False while HA is booting and window states are not known yet.

        Acting on a half-loaded state machine would read every window as
        closed and restore (then forget) the memorized climate state. After
        STARTUP_GRACE, unavailable windows are treated as closed again so a
        dead sensor cannot block the room forever.
        """
        if not self.hass.is_running:
            return False
        if time.monotonic() - self._setup_ts >= STARTUP_GRACE:
            return True
        for e in self.windows:
            st = self.hass.states.get(e)
            if st is None or st.state in ("unavailable", "unknown"):
                return False
        return True

    # ── main evaluation ──────────────────────────────────────────────────────
    async def _async_update_data(self) -> dict:
        indoor = self._indoor_avg()
        self._sample_trend(indoor)

        outdoor = self._outdoor_temp()

        delta = None
        if indoor is not None and outdoor is not None:
            delta = round(indoor - outdoor, 2)

        if self._track_open_since():
            await self._persist()

        winter = self.winter
        house = self._house
        open_windows = self._open_windows()
        available = [
            e
            for e in self.windows
            if (st := self.hass.states.get(e))
            and st.state not in ("unavailable", "unknown")
        ]
        data = {
            "indoor": indoor,
            "outdoor": outdoor,
            "delta": delta,
            "open_count": len(open_windows),
            "windows_open": len(open_windows),
            "windows_total": len(available),
            # Clim uses the static option delay; notifications use the live number.
            "open_delayed_clim": self._open_delayed(
                self._opt(CONF_OPEN_DELAY, DEFAULT_OPEN_DELAY)
            ),
            "open_delayed_notify": self._open_delayed(self.notify_delay_s),
            "trend_rising": self._trend_rising(),
            "raining": self._is_raining(),
            "open_names": self._open_names(),
            "open_ids": open_windows,
            "winter": winter,
            # Winter: windows open longer than the home-wide maximum.
            "overdue_ids": (
                self._opened_for(house.winter_max_open_s) if winter else []
            ),
        }
        # Distinct reasons airing is no longer useful (drives the message).
        data["airing_reasons"] = self._airing_reasons(data)

        await self._evaluate_and_act(data)
        return data

    def _airing_reasons(self, data: dict) -> list[str]:
        """Which conditions make airing no longer useful (open long enough)."""
        # Winter is driven by the open time alone, never by the temperature.
        if data["winter"]:
            return [REASON_MAX_DURATION] if data["overdue_ids"] else []
        if not data["open_delayed_notify"]:
            return []
        reasons: list[str] = []
        threshold = self._opt(CONF_THRESHOLD, DEFAULT_THRESHOLD)
        delta = data["delta"]
        if delta is not None:
            if delta < 0:
                reasons.append("outdoor_warmer")   # outside is now warmer
            elif delta < threshold:
                reasons.append("delta_low")         # marginal benefit left
        if self._opt(CONF_USE_TREND, False) and data["trend_rising"]:
            reasons.append("trend_rising")          # room warming despite open
        return reasons

    def _can_cool(self, entity_id: str) -> bool:
        """An AC, as opposed to a heat-only device such as a radiator.

        `hvac_modes` is a capability: it is exposed even while the unit is off.
        """
        state = self.hass.states.get(entity_id)
        modes = state.attributes.get("hvac_modes") if state else None
        return any(mode in COOLING_MODES for mode in modes or ())

    def _climates_to_cut(self, winter: bool) -> list[str]:
        """Climates to turn off: in winter, heat-only ones stay on by default."""
        if not winter or self._opt(CONF_WINTER_CUT_HEAT_ONLY, False):
            return self.climates
        return [c for c in self.climates if self._can_cool(c)]

    def _snapshot_climate(self, entity_id: str) -> dict | None:
        """Capture what is needed to put a running climate back as it was."""
        state = self.hass.states.get(entity_id)
        if state is None or state.state in CLIMATE_OFF_STATES:
            return None
        snap = {"hvac_mode": state.state}
        for attr in CLIMATE_RESTORE_ATTRS:
            value = state.attributes.get(attr)
            if value is not None:
                snap[attr] = value
        return snap

    async def _restore_climate(self, entity_id: str, snap: dict) -> None:
        """Restore a climate from its snapshot (mode first, then setpoints)."""
        calls: list[tuple[str, dict]] = [
            ("set_hvac_mode", {"hvac_mode": snap["hvac_mode"]}),
        ]
        temps = {
            k: snap[k]
            for k in ("temperature", "target_temp_low", "target_temp_high")
            if k in snap
        }
        if temps:
            calls.append(("set_temperature", temps))
        for attr in ("fan_mode", "preset_mode", "swing_mode"):
            if attr in snap:
                calls.append((f"set_{attr}", {attr: snap[attr]}))
        for service, extra in calls:
            try:
                await self.hass.services.async_call(
                    "climate", service,
                    {"entity_id": entity_id, **extra}, blocking=True,
                )
            except Exception as err:  # noqa: BLE001 - best effort per attribute
                _LOGGER.warning(
                    "%s: climate.%s on %s failed: %s",
                    self.name, service, entity_id, err,
                )

    async def _evaluate_and_act(self, data: dict) -> None:
        # HA just rebooted and window states are not loaded yet: do nothing,
        # the persisted memory is kept until states are trustworthy.
        if not self._states_ready():
            _LOGGER.debug("%s: states not ready, skipping evaluation", self.name)
            return
        if not self._season_known():
            _LOGGER.debug("%s: season not known yet, skipping evaluation", self.name)
            return

        dirty = False

        # ── Climate control (deterministic action; stays in the integration) ─
        if self._opt(CONF_MANAGE_CLIM, False) and self.climates:
            if data["open_delayed_clim"] and not self._clim_memorized:
                saved = {
                    c: snap
                    for c in self._climates_to_cut(data["winter"])
                    if (snap := self._snapshot_climate(c)) is not None
                }
                if saved:
                    await self.hass.services.async_call(
                        "climate", "turn_off",
                        {"entity_id": list(saved)}, blocking=False,
                    )
                    self._clim_saved = saved
                    self._clim_memorized = True
                    dirty = True
            elif data["open_count"] == 0 and self._clim_memorized:
                if self._clim_saved:
                    for c, snap in self._clim_saved.items():
                        await self._restore_climate(c, snap)
                else:
                    # Legacy store (no snapshot): fall back to a plain turn_on.
                    await self.hass.services.async_call(
                        "climate", "turn_on",
                        {"entity_id": self.climates}, blocking=False,
                    )
                self._clim_saved = {}
                self._clim_memorized = False
                dirty = True

        # ── Airing alert (signal the human via event; dedup on the edge) ─────
        if data["winter"]:
            dirty |= self._process_winter_alerts(data)
        else:
            if self._winter_alerts:
                self._winter_alerts = {}
                dirty = True
            if data["airing_reasons"] and not self._airing_sent:
                self._fire(ALERT_AIRING, data)
                self._airing_sent = True
                dirty = True
        if data["open_count"] == 0 and self._airing_sent:
            self._airing_sent = False
            dirty = True

        # ── Rain alert ───────────────────────────────────────────────────────
        rain_now = (
            self._opt(CONF_RAIN_ALERT, False)
            and data["open_delayed_notify"]
            and data["raining"]
        )
        if rain_now and not self._rain_sent:
            self._fire(ALERT_RAIN, data)
            self._rain_sent = True
            dirty = True
        elif (data["open_count"] == 0 or not data["raining"]) and self._rain_sent:
            self._rain_sent = False
            dirty = True

        if dirty:
            await self._persist()

    def _process_winter_alerts(self, data: dict) -> bool:
        """Alert per window, with reminders; True if the memory changed.

        Tracked per window so that one closing does not silence another, and
        one event gathers the windows due at the same time.
        """
        house = self._house
        now = dt_util.utcnow()
        dirty = False

        for e in list(self._winter_alerts):
            if e not in self._open_since:
                del self._winter_alerts[e]
                dirty = True

        due: list[str] = []
        reminder = 0
        interval = timedelta(seconds=house.reminder_interval_s)
        for e in data["overdue_ids"]:
            sent = self._winter_alerts.get(e)
            if sent is None:
                count = 1
            elif sent["count"] > house.max_reminders:
                continue
            else:
                last = dt_util.parse_datetime(sent["last"])
                if last is not None and now - last < interval:
                    continue
                count = sent["count"] + 1
            self._winter_alerts[e] = {"count": count, "last": now.isoformat()}
            reminder = max(reminder, count - 1)
            due.append(e)

        if due:
            oldest = min(self._open_since[e] for e in due)
            self._fire(
                ALERT_AIRING,
                {
                    **data,
                    "open_names": self._names_of(due),
                    "open_ids": due,
                },
                reminder=reminder,
                open_minutes=int((now - oldest).total_seconds() // 60),
            )
            dirty = True
        return dirty

    @callback
    def _fire(
        self,
        alert_type: str,
        data: dict,
        reminder: int = 0,
        open_minutes: int | None = None,
    ) -> None:
        area = ar.async_get(self.hass).async_get_area(self.area_id)
        self.hass.bus.async_fire(
            EVENT_ALERT,
            {
                "entry_id": self.entry.entry_id,
                "type": alert_type,
                "area_id": self.area_id,
                "area_name": area.name if area else self.area_id,
                "delta": data["delta"],
                "indoor": data["indoor"],
                "outdoor": data["outdoor"],
                "windows": data["open_names"],
                "window_ids": data["open_ids"],
                "reasons": data.get("airing_reasons", []),
                "winter": data["winter"],
                "reminder": reminder,
                "open_minutes": open_minutes,
            },
        )
