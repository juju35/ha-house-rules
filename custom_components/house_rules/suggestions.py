"""Rules suggested from the habits of the house (the panel's Suggestions tab).

Once a night (and on demand), the last LOOKBACK days of the recorder are read for the switches no rule drives yet:
- auto_off: a switch turned off, again and again, about the same time after it was turned on;
- standby_cut: a switch whose power sensor (same device) stays low, night after night, while it is on.
Nothing is created: a suggestion is a rule ready to paste in the editor, or to dismiss for good.
"""

from __future__ import annotations

import logging
import math
from datetime import timedelta
from typing import TYPE_CHECKING, Any

from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util

from .const import AUTO_OFF, STANDBY_CUT

if TYPE_CHECKING:
    from .manager import HouseRules

_LOGGER = logging.getLogger(__name__)

LOOKBACK = 30  # days of history read
MIN_PERIODS = 8  # times a switch was turned off after about the same time
SPREAD = 0.35  # the middle half of those times within ±35 % of their median
MIN_ON, MAX_ON = 120, 6 * 3600  # on periods that count (seconds)
MIN_NIGHTS = 10  # nights with the switch on and a low draw
STANDBY_MAX = 10.0  # W: a draw at night under this is standby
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
        out.update(rule.cfg.get("loads") or [])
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


async def async_analyze(manager: HouseRules) -> list[dict[str, Any]]:
    """The suggestions for now (the dismissed ones left out)."""
    hass = manager.hass
    if "recorder" not in hass.config.components:
        return []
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
        e: p
        for e in switches
        if (p := _power_sensor(registry, e)) and _rule_id(STANDBY_CUT, e) not in dismissed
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
