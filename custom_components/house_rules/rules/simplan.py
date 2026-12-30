"""presence_sim: the evening planned for each light - by the rule, or for a rule not saved yet (the panel's preview)."""

from __future__ import annotations

import logging
import random
from datetime import datetime, timedelta
from typing import TYPE_CHECKING, Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util

if TYPE_CHECKING:
    from ..manager import HouseRules

_LOGGER = logging.getLogger(__name__)

# The learned habits: the day in 5-minute slots.
SLOT = 300
SLOTS = 86400 // SLOT


class SimPlan:
    """What the evening is drawn from: the configuration of a presence_sim rule and the recorder's history."""

    id: str
    cfg: dict[str, Any]
    hass: HomeAssistant
    manager: HouseRules
    draw = 0  # Another evening drawn from the same habits (the preview): 0 is the one of the day.

    def clear_plan(self) -> None:
        self.plan: dict[str, list[tuple[float, float]]] = {}  # light -> on periods, seconds since midnight
        self.plan_day: str | None = None
        self.source = ""  # "history" / "habits" / "random"
        self.guessed: list[str] = []  # The lights without history: their periods are at random.

    def expected(self, light: str) -> list[tuple[float, float]]:
        """The planned periods of a light, within the windows: outside, the simulation does not run."""
        windows = []
        for window in self.cfg["windows"]:
            start, end = (t.hour * 3600 + t.minute * 60 + t.second for t in (window["start"], window["end"]))
            windows += [(start, end)] if start <= end else [(0, end), (start, 86400)]
        return sorted(
            (max(a, start), min(b, end))
            for a, b in self.plan.get(light, [])
            for start, end in windows or [(0, 86400)]
            if max(a, start) < min(b, end)
        )

    async def _make_plan(self, now: datetime) -> None:
        """Today's on periods of each light: its history `days_back` days ago (or, learned, its habits on this
        weekday), else random ones within the windows."""
        day = now.date().isoformat()
        jitter = self.cfg["jitter"].total_seconds()
        history = await self._past(now)
        self.plan = {}
        self.guessed = []
        for light in self.cfg["lights"]:
            seed = f"{self.id}|{light}|{day}" + (f"|{self.draw}" if self.draw else "")
            rand = random.Random(seed)  # noqa: S311 - not security: stable over a restart
            periods = history.get(light)
            if periods is None:
                periods = self._random_periods(rand)
                self.guessed.append(light)
            if self.cfg["mode"] == "learned":
                # Each period on its own: moved, and made longer or shorter.
                stretch = self.cfg["duration_jitter"] / 100
                plan = []
                for start, end in periods:
                    shift = rand.uniform(-jitter, jitter)
                    length = (end - start) * rand.uniform(1 - stretch, 1 + stretch)
                    plan.append((start + shift, start + shift + max(60.0, length)))
                self.plan[light] = plan
            else:
                shift = rand.uniform(-jitter, jitter)
                self.plan[light] = [(start + shift, end + shift) for start, end in periods]
        self.plan_day = day
        self.source = ("habits" if self.cfg["mode"] == "learned" else "history") if history else "random"

    async def _past(self, now: datetime) -> dict[str, list[tuple[float, float]]]:
        """What the evening is drawn from: the habits of the weekday, or the day to replay."""
        if self.cfg["mode"] == "learned":
            return await self._habits(now)
        return await self._history(now, self.cfg["days_back"])

    async def _habits(self, now: datetime) -> dict[str, list[tuple[float, float]]]:
        """When each light is usually on this weekday: the 5-minute slots it was on in at least half of the last
        `weeks` same weekdays, joined into periods."""
        weeks = self.cfg["weeks"]
        counts: dict[str, list[int]] = {}
        seen = 0
        for week in range(1, weeks + 1):
            day = await self._history(now, 7 * week)
            if not day:
                continue
            seen += 1
            for light, periods in day.items():
                bins = counts.setdefault(light, [0] * SLOTS)
                for start, end in periods:
                    for slot in range(int(start // SLOT), min(SLOTS, int(-(-end // SLOT)))):
                        bins[slot] += 1
        if not seen:
            return {}
        out: dict[str, list[tuple[float, float]]] = {}
        for light, bins in counts.items():
            periods: list[tuple[float, float]] = []
            start: int | None = None
            for slot, count in enumerate([*bins, 0]):
                if count * 2 >= seen and count:
                    start = slot if start is None else start
                elif start is not None:
                    periods.append((start * SLOT, slot * SLOT))
                    start = None
            out[light] = periods
        return out

    def _random_periods(self, rand: random.Random) -> list[tuple[float, float]]:
        """One period per window: a start in its first half, 20 min to 2 h, never past its end."""
        out = []
        for window in self.cfg["windows"]:
            start = window["start"].hour * 3600 + window["start"].minute * 60
            end = window["end"].hour * 3600 + window["end"].minute * 60
            if end <= start:
                end += 86400
            begin = rand.uniform(start, start + (end - start) / 2)
            length = rand.uniform(1200, 7200)
            stop = min(begin + length, end)
            # A period past midnight is replayed the same evening (its end wraps on the next day's plan).
            out.append((begin % 86400, stop % 86400 if stop % 86400 > begin % 86400 else 86400))
        return out

    async def _history(self, now: datetime, days_back: int) -> dict[str, list[tuple[float, float]]]:
        """The on periods of the lights that day (seconds since its midnight); empty without the recorder."""
        if "recorder" not in self.hass.config.components:
            return {}
        try:
            from homeassistant.components.recorder import get_instance, history
        except ImportError:
            return {}
        start = dt_util.start_of_local_day(now - timedelta(days=days_back))
        end = start + timedelta(days=1)
        try:
            states = await get_instance(self.hass).async_add_executor_job(
                history.get_significant_states,
                self.hass,
                start,
                end,
                list(self.cfg["lights"]),
                None,
                True,  # include_start_time_state
                False,  # significant_changes_only
            )
        except Exception as err:  # noqa: BLE001 - no history: a random evening instead
            _LOGGER.warning("%s: no history: %s", self.id, err)
            return {}
        out: dict[str, list[tuple[float, float]]] = {}
        for light, changes in states.items():
            periods: list[tuple[float, float]] = []
            on_since: float | None = None
            for st in changes:
                at = max(0.0, (st.last_changed - start).total_seconds())
                if st.state == "on" and on_since is None:
                    on_since = at
                elif st.state != "on" and on_since is not None:
                    periods.append((on_since, at))
                    on_since = None
            if on_since is not None:
                periods.append((on_since, 86400.0))
            out[light] = periods
        return out

    def _room(self, light: str) -> str | None:
        """The room of a light: the one of House Rules it belongs to, else its Home Assistant area."""
        for name, room in self.manager.rooms.items():
            lights = [room.get("light"), *(room.get("lights") or [])]
            if light in lights:
                return name
        entry = er.async_get(self.hass).async_get(light)
        area = entry.area_id if entry else None
        if entry and not area and entry.device_id:
            device = dr.async_get(self.hass).async_get(entry.device_id)
            area = device.area_id if device else None
        found = ar.async_get(self.hass).async_get_area(area) if area else None
        return found.name if found else None


class SimDraft(SimPlan):
    """The evening of a rule being written: nothing is switched, saved or journaled."""

    def __init__(self, manager: HouseRules, cfg: dict[str, Any], draw: int = 0) -> None:
        self.manager = manager
        self.hass = manager.hass
        self.cfg = cfg
        self.id = cfg["id"]
        self.draw = draw
        self.clear_plan()

    async def _past(self, now: datetime) -> dict[str, list[tuple[float, float]]]:
        """Read once for the same lights and days: another draw, other hours or another shift read nothing again."""
        cfg = self.cfg
        days = cfg["weeks"] if cfg["mode"] == "learned" else cfg["days_back"]
        key = (tuple(sorted(cfg["lights"])), cfg["mode"], days, now.date(), now.hour)
        if self.manager.preview_past is None or self.manager.preview_past[0] != key:
            history = await super()._past(now)
            if not history:
                return history
            self.manager.preview_past = (key, history)
        return self.manager.preview_past[1]

    async def async_preview(self) -> dict[str, Any]:
        await self._make_plan(dt_util.now())
        lights = self.cfg["lights"]
        return {
            "plan": {light: [[round(a), round(b)] for a, b in self.expected(light)] for light in lights},
            "rooms": {light: self._room(light) for light in lights},
            "random": self.guessed,
        }
