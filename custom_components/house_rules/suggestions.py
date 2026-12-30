"""Rules suggested from the habits of the house (the panel's Suggestions tab).

Once a night (and on demand), the last LOOKBACK days of the recorder are read for the switches no rule drives yet:
- auto_off: a switch turned off, again and again, about the same time after it was turned on;
- standby_cut: a switch whose power sensor (same device) stays low, night after night, while it is on;
- vacuum_follow: a robot vacuum with a current-room sensor, the rooms described, and no rule lighting its way.
Nothing is created: a suggestion is a rule ready to paste in the editor, or to dismiss for good.
"""

from __future__ import annotations

import logging
import math
from datetime import timedelta
from typing import TYPE_CHECKING, Any

from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util

from .const import AUTO_OFF, STANDBY_CUT, VACUUM_FOLLOW

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

    from .manager import HouseRules

_LOGGER = logging.getLogger(__name__)

LOOKBACK = 30  # days of history read
MIN_PERIODS = 8  # times a switch was turned off after about the same time
SPREAD = 0.35  # the middle half of those times within ±35 % of their median
MIN_ON, MAX_ON = 120, 6 * 3600  # on periods that count (seconds)
MIN_NIGHTS = 10  # nights with the switch on and a low draw
STANDBY_MAX = 10.0  # W: a draw at night under this is standby
USES_SHOWN = 8  # the last uses of an appliance shown by the wizard
MIN_USE = 10  # seconds: shorter is a switch pressed by mistake
NIGHT = range(1, 5)  # 01:00 - 05:00, local time


def _quantile(values: list[float], q: float) -> float:
    ordered = sorted(values)
    pos = (len(ordered) - 1) * q
    low, high = math.floor(pos), math.ceil(pos)
    return ordered[low] + (ordered[high] - ordered[low]) * (pos - low)


def _hms(seconds: float) -> str:
    seconds = int(seconds)
    return f"{seconds // 3600:02d}:{seconds % 3600 // 60:02d}:00"


def driven(manager: HouseRules) -> set[str]:
    """Every entity a rule drives or watches already."""
    out: set[str] = set()
    for rule in manager.rules.values():
        out.update(rule.targets())
        out.update(rule.controlled())
        out.update(p["entity_id"] for p in rule.cfg.get("plugs") or [])
        out.update(load if isinstance(load, str) else load["entity_id"] for load in rule.cfg.get("loads") or [])
    return out


def on_periods(changes: list[Any]) -> list[float]:
    """The lengths of the on periods that ended (on → off)."""
    out: list[float] = []
    since = None
    for st in changes:
        if st.state == "on" and since is None:
            since = st.last_changed
        elif st.state == "off" and since is not None:
            out.append((st.last_changed - since).total_seconds())
            since = None
    return out


async def async_usage(hass: HomeAssistant, entity: str) -> dict[str, Any]:
    """How long an appliance stayed on, each time, over the last LOOKBACK days: the wizard shows what a delay would
    have cut. Empty without the recorder."""
    if "recorder" not in hass.config.components:
        return {"count": 0, "seconds": []}
    try:
        from homeassistant.components.recorder import get_instance, history

        states = await get_instance(hass).async_add_executor_job(
            history.get_significant_states,
            hass,
            dt_util.utcnow() - timedelta(days=LOOKBACK),
            None,
            [entity],
            None,
            False,
            False,
        )
    except Exception as err:  # noqa: BLE001 - no figure rather than a failure
        _LOGGER.debug("usage of %s: no history: %s", entity, err)
        return {"count": 0, "seconds": []}
    periods = [round(p) for p in on_periods(states.get(entity, [])) if p >= MIN_USE]
    return {"count": len(periods), "seconds": periods[-USES_SHOWN:]}


def auto_off_duration(periods: list[float]) -> float | None:
    """A regular on time (seconds, rounded up to 5 min), or None."""
    periods = [p for p in periods if MIN_ON <= p <= MAX_ON]
    if len(periods) < MIN_PERIODS:
        return None
    median = _quantile(periods, 0.5)
    q1, q3 = _quantile(periods, 0.25), _quantile(periods, 0.75)
    if q1 < median * (1 - SPREAD) or q3 > median * (1 + SPREAD):
        return None
    return math.ceil(q3 / 300) * 300


def standby_nights(rows: list[dict[str, Any]]) -> tuple[int, float]:
    """Nights whose hours (01-05) all drew a little (standby, not off): their count and the highest such draw."""
    nights: dict[str, list[float]] = {}
    for row in rows:
        start = row.get("start")
        mean = row.get("mean")
        if start is None or mean is None:
            continue
        when = dt_util.as_local(dt_util.utc_from_timestamp(start) if isinstance(start, (int, float)) else start)
        if when.hour in NIGHT:
            nights.setdefault(when.date().isoformat(), []).append(float(mean))
    low = [max(values) for values in nights.values() if values and all(0.5 <= v < STANDBY_MAX for v in values)]
    return len(low), max(low, default=0.0)


def _power_sensor(registry: er.EntityRegistry, entity: str) -> str | None:
    """The power sensor on the device of a switch."""
    entry = registry.async_get(entity)
    if entry is None or entry.device_id is None:
        return None
    for other in er.async_entries_for_device(registry, entry.device_id):
        if other.domain != "sensor":
            continue
        if (other.device_class or other.original_device_class) == "power" or other.unit_of_measurement == "W":
            return other.entity_id
    return None


def _rule_id(kind: str, entity: str) -> str:
    return f"{kind}_{entity.split('.', 1)[1]}"[:64]


def room_sensor(hass: Any, vacuum: str) -> str | None:
    """The current-room sensor of a robot vacuum: a sensor of its device (or named after it) about its room."""
    registry = er.async_get(hass)
    entry = registry.async_get(vacuum)
    candidates = []
    if entry is not None and entry.device_id is not None:
        candidates = [
            e.entity_id for e in er.async_entries_for_device(registry, entry.device_id) if e.domain == "sensor"
        ]
    name = vacuum.split(".", 1)[1]
    candidates += [s.entity_id for s in hass.states.async_all("sensor") if s.entity_id.startswith(f"sensor.{name}_")]
    candidates = list(dict.fromkeys(candidates))
    # "current_room" first, then any room / segment sensor that is not a counter or a setting.
    for test in (lambda c: c.endswith(("current_room", "_room")), lambda c: "room" in c or "segment" in c):
        found = [c for c in candidates if test(c) and not any(w in c for w in ("count", "number", "cleaned"))]
        if found:
            return found[0]
    return None


def vacuum_suggestions(manager: HouseRules) -> list[dict[str, Any]]:
    """A vacuum_follow rule per robot whose room sensor is known, once rooms with lights are described."""
    if any(rule.type == VACUUM_FOLLOW for rule in manager.rules.values()):
        return []
    lit = [name for name, room in manager.rooms.items() if room.get("light") or room.get("lights")]
    if not lit:
        return []
    out = []
    for state in manager.hass.states.async_all("vacuum"):
        rid = _rule_id(VACUUM_FOLLOW, state.entity_id)
        sensor = room_sensor(manager.hass, state.entity_id)
        if sensor is None or rid in manager.dismissed:
            continue
        out.append(
            {
                "id": rid,
                "type": VACUUM_FOLLOW,
                "entity_id": state.entity_id,
                "count": len(lit),
                "sensor": sensor,
                "rule": {"id": rid, "type": VACUUM_FOLLOW, "vacuum": state.entity_id, "room_sensor": sensor},
            }
        )
    return out


async def async_analyze(manager: HouseRules) -> list[dict[str, Any]]:
    """The suggestions for now (the dismissed ones left out)."""
    hass = manager.hass
    found = vacuum_suggestions(manager)
    if "recorder" not in hass.config.components:
        return found
    return found + await _from_history(manager)


async def _from_history(manager: HouseRules) -> list[dict[str, Any]]:
    hass = manager.hass
    try:
        from homeassistant.components.recorder import get_instance, history, statistics
    except ImportError:
        return []
    taken = driven(manager)
    dismissed = set(manager.dismissed)
    switches = [
        s.entity_id
        for s in hass.states.async_all("switch")
        if s.entity_id not in taken and _rule_id(AUTO_OFF, s.entity_id) not in dismissed
    ]
    # The recorder is read in one go: at most this many switches.
    switches = switches[:200]
    if not switches:
        return []
    start = dt_util.utcnow() - timedelta(days=LOOKBACK)
    recorder = get_instance(hass)
    try:
        states = await recorder.async_add_executor_job(
            history.get_significant_states, hass, start, None, switches, None, False, False
        )
    except Exception as err:  # noqa: BLE001 - no suggestion rather than a failure
        _LOGGER.debug("suggestions: no history: %s", err)
        return []
    out: list[dict[str, Any]] = []
    for entity, changes in states.items():
        periods = [p for p in on_periods(changes) if MIN_ON <= p <= MAX_ON]
        if (seconds := auto_off_duration(periods)) is None:
            continue
        rid = _rule_id(AUTO_OFF, entity)
        out.append(
            {
                "id": rid,
                "type": AUTO_OFF,
                "entity_id": entity,
                "count": len(periods),
                "minutes": round(_quantile(periods, 0.5) / 60),
                "rule": {"id": rid, "type": AUTO_OFF, "entity_id": [entity], "duration": _hms(seconds)},
            }
        )
    registry = er.async_get(hass)
    sensors = {
        e: p for e in switches if (p := _power_sensor(registry, e)) and _rule_id(STANDBY_CUT, e) not in dismissed
    }
    if sensors:
        try:
            stats = await recorder.async_add_executor_job(
                statistics.statistics_during_period,
                hass,
                start,
                None,
                set(sensors.values()),
                "hour",
                None,
                {"mean"},
            )
        except Exception as err:  # noqa: BLE001
            _LOGGER.debug("suggestions: no statistics: %s", err)
            stats = {}
        for entity, sensor in sensors.items():
            nights, highest = standby_nights(stats.get(sensor, []))
            if nights < MIN_NIGHTS:
                continue
            rid = _rule_id(STANDBY_CUT, entity)
            below = math.ceil(highest + 2)
            out.append(
                {
                    "id": rid,
                    "type": STANDBY_CUT,
                    "entity_id": entity,
                    "count": nights,
                    "watts": round(highest, 1),
                    "kwh_year": round(highest * 8 * 365 / 1000, 1),
                    "rule": {
                        "id": rid,
                        "type": STANDBY_CUT,
                        "plugs": [{"entity_id": entity, "power": sensor}],
                        "below": below,
                    },
                }
            )
    return out
