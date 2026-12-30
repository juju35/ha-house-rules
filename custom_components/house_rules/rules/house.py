"""departure_check (what was left on when everyone left) and presence_sim (lights as if someone were home)."""

from __future__ import annotations

import asyncio
import logging
import random
from datetime import datetime, timedelta
from typing import Any

from homeassistant.core import CALLBACK_TYPE, Event, HomeAssistant, callback
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util

from ..const import DEPARTURE_CHECK, PRESENCE_SIM, ST_ACTIVE, ST_ALERT, ST_ARMED, ST_IDLE, ST_WAITING
from .base import UNAVAILABLE, Rule
from .evening import NO_ANSWER, RETRY, UNREACHABLE, Evenings, lit

_LOGGER = logging.getLogger(__name__)

# The learned habits of presence_sim: the day in 5-minute slots.
SLOT = 300
SLOTS = 86400 // SLOT

# The state of a watched entity that was left on / open / unlocked, by domain (any other domain: "on").
LEFT_STATES: dict[str, tuple[str, ...]] = {
    "lock": ("unlocked", "unlocking", "open", "opening"),
    "cover": ("open", "opening"),
    "media_player": ("on", "playing", "paused", "buffering"),
    "climate": ("heat", "cool", "heat_cool", "auto", "dry", "fan_only"),
    "water_heater": ("eco", "electric", "performance", "high_demand", "heat_pump", "gas", "on"),
    "vacuum": ("cleaning",),
}
# How an entity is put right: lock it, close it, otherwise turn it off. A sensor cannot be.
FIX_SERVICES: dict[str, tuple[str, str]] = {
    "lock": ("lock", "lock"),
    "cover": ("cover", "close_cover"),
    "vacuum": ("vacuum", "return_to_base"),
}
NOT_FIXABLE = ("binary_sensor", "sensor", "device_tracker", "person", "event")


def left_on(hass: HomeAssistant, entity: str) -> bool:
    st = hass.states.get(entity)
    if st is None or st.state in UNAVAILABLE:
        return False
    return st.state in LEFT_STATES.get(st.domain, ("on",))


class DepartureCheck(Rule):
    """Everyone gone for `delay`: what was left on / open / unlocked is listed in a notification whose "fix" button
    (or `auto_fix`) puts it right."""

    type = DEPARTURE_CHECK
    notify_buttons = ("fix", "ack")

    def __init__(self, *args: Any) -> None:
        super().__init__(*args)
        self._pending: CALLBACK_TYPE | None = None
        self.left: list[str] = []
        self.was_gone = False

    async def async_start(self) -> None:
        self.was_gone = self.gone()
        people = self.cfg["people"] or [p.entity_id for p in self.hass.states.async_all("person")]
        self.track(people, self._on_person)
        self.track(self.cfg["watch"], self._on_watched)

    def gone(self) -> bool:
        people = self.cfg["people"]
        if not people:
            return self.manager.away()
        return all(self.value(p) not in ("home", None) for p in people)

    def fixable(self) -> list[str]:
        targets = self.cfg.get("fix") or self.cfg["watch"]
        return [e for e in targets if e.split(".", 1)[0] not in NOT_FIXABLE]

    @callback
    def _on_person(self, _event: Event) -> None:
        """Only the house becoming empty starts a check (not someone already away moving between zones)."""
        gone = self.gone()
        became_empty = gone and not self.was_gone
        self.was_gone = gone
        if became_empty:
            delay = self.cfg["delay"].total_seconds()
            if self._pending is None and not self.left:
                if delay:
                    self._pending = self.later(delay, self._check)
                else:
                    self.hass.async_create_task(self._check())
        elif not gone:
            self.cancel_later(self._pending)
            self._pending = None
            if self.left:
                self.left = []
                self.detail = ""
                self.log("back_home", "", "ok")
        self.manager.update()

    @callback
    def _on_watched(self, _event: Event) -> None:
        if not self.left:
            return
        self.left = [e for e in self.cfg["watch"] if left_on(self.hass, e)]
        self.detail = ", ".join(map(self.friendly, self.left))
        if not self.left:
            self.log("all_off", "", "ok")
        self.manager.update()

    async def _check(self, _now: datetime | None = None) -> None:
        self._pending = None
        if not self.gone():
            return
        if not self.active():
            self.skip()
            return
        left = [e for e in self.cfg["watch"] if left_on(self.hass, e)]
        if not left:
            self.log("checked", "nothing left on", "ok")
            return
        self.left = left
        self.detail = names = ", ".join(map(self.friendly, left))
        if self.cfg["auto_fix"]:
            fixed = await self._fix()
            # What was left on (the default message), and in `fixed` what was put right.
            message = self.cfg.get("message") or names
            await self.notify(None, message, self.cfg["critical"], left=names, fixed=", ".join(fixed))
        else:
            await self.notify(None, self.cfg.get("message") or self.detail, self.cfg["critical"], left=self.detail)
            self.log("left_on", self.detail, "active")
        self.manager.update()

    async def _fix(self) -> list[str]:
        """Put right what is left on and can be; the names of what was."""
        fixed: list[str] = []
        for entity in self.fixable():
            if not left_on(self.hass, entity):
                continue
            domain, service = FIX_SERVICES.get(entity.split(".", 1)[0], ("homeassistant", "turn_off"))
            if await self.manager.call(domain, service, {"entity_id": entity}):
                fixed.append(entity)
        names = [self.friendly(e) for e in fixed]
        self.log("fixed", ", ".join(names) or "nothing to fix", "ok")
        # What is still on once the calls are done (a lock or a cover takes a while: they leave the list as they move).
        self.left = [e for e in self.cfg["watch"] if e not in fixed and left_on(self.hass, e)]
        self.detail = ", ".join(map(self.friendly, self.left))
        return names

    def alert_active(self) -> bool:
        return bool(self.left)

    def can_fix(self) -> bool:
        """Someone came home since the notification: Fix it no longer turns things off behind their back."""
        return self.gone()

    async def async_fix(self) -> None:
        await self._fix()
        self.manager.update()

    async def async_acknowledge(self) -> None:
        if self.left:
            self.log("acknowledged", self.detail, "ok")
        self.left = []
        self.detail = ""
        self.manager.update()

    async def async_cancel(self) -> None:
        self.cancel_later(self._pending)
        self._pending = None
        await self.async_acknowledge()

    async def async_test(self) -> None:
        """Test: what would be listed now (no notification, nothing put right)."""
        left = [self.friendly(e) for e in self.cfg["watch"] if left_on(self.hass, e)]
        self.log("test", ", ".join(left) or "nothing left on", "ok")

    def current_state(self) -> str:
        if self.left:
            return ST_ALERT
        return ST_WAITING if self._pending else ST_ARMED

    def attributes(self) -> dict[str, Any]:
        return {
            "watch": self.cfg["watch"],
            "left_on": list(self.left),
            "now_on": [e for e in self.cfg["watch"] if left_on(self.hass, e)],
            "pending": self._pending is not None,
        }


class PresenceSim(Rule):
    """While on vacation (or nobody home), within the windows: the lights do what they did `days_back` days ago,
    shifted by up to `jitter` (at random when there is no history)."""

    type = PRESENCE_SIM

    def __init__(self, *args: Any) -> None:
        super().__init__(*args)
        self.plan: dict[str, list[tuple[float, float]]] = {}  # light -> on periods, seconds since midnight
        self.plan_day: str | None = None
        self.source = ""  # "history" / "random"
        self._lock = asyncio.Lock()  # The minute's check and a retry asked from the panel never act at once.

    @property
    def lit(self) -> list[str]:
        """The lights the simulation turned on (persisted: after a restart it still turns them off)."""
        return self.data.setdefault("lit", [])

    @property
    def evenings(self) -> Evenings:
        """What the simulation really did, today and the evenings before (persisted)."""
        return Evenings(self.data.setdefault("evenings", {}))

    async def async_start(self) -> None:
        day, seconds = _clock(dt_util.now())
        for light in list(self.lit):
            if self.value(light) == "off":
                self.lit.remove(light)
                self.evenings.close(day, seconds, light)
            else:
                # Still on from before the restart (or not back yet): the rule's again, turned off when its period ends.
                self.manager.arbiter.adopt(self.id, light)
        self.every(60, self._tick)

    async def async_stop(self) -> None:
        await self._release_all()
        await super().async_stop()

    def controlled(self) -> list[str]:
        return list(self.cfg["lights"])

    def running(self) -> bool:
        when = self.manager.vacation if self.cfg["when"] == "vacation" else self.manager.away()
        return bool(when) and self.active() and self.in_windows()

    async def _tick(self, _now: datetime | None = None) -> None:
        async with self._lock:
            await self._advance()

    async def async_retry(self, light: str) -> None:
        """The panel's Retry: ask a light that did not answer again, now (a device to poll is read first)."""
        async with self._lock:
            if light in self.evenings.failing(_clock(dt_util.now())[0]):
                if self.value(light) in (None, *UNAVAILABLE):
                    await self.manager.call("homeassistant", "update_entity", {"entity_id": light})
                await self._advance(retry=light)

    async def _advance(self, retry: str | None = None) -> None:
        now = dt_util.now()
        day, seconds = _clock(now)
        if self.plan_day != day and self.enabled:
            # Today's plan, once a day, running or not: the Activity tab shows it.
            await self._make_plan(now)
        self.evenings.turn(day)
        if not self.running():
            if self.lit:
                await self._release_all()
                self.log("stopped", "", "ok")
            else:
                self.evenings.close(day, seconds)
            return
        for light in self.cfg["lights"]:
            period = next(((a, b) for a, b in self.expected(light) if a <= seconds < b), None)
            if period is not None:
                record = self.evenings.record(day, light, period)
                self.evenings.close(day, seconds, light, but=record)
                await self._light(record, seconds, light == retry)
                continue
            self.evenings.close(day, seconds, light)
            if light in self.lit:
                self.lit.remove(light)
                await self.manager.arbiter.release(self.id, light)
                self.log("sim_off", self.friendly(light), "ok")
        self.manager.save()
        self.manager.update()

    async def _light(self, record: dict[str, Any], seconds: int, now: bool) -> None:
        """A light within one of its periods: turned on, then checked each minute. One that does not light is asked
        again at a slower and slower pace (`now`: at once); one turned off by hand is left alone."""
        light = record["light"]
        if self._seen_on(record, seconds) or record["hand"]:
            return
        state = self.value(light)
        if state in (None, *UNAVAILABLE):
            # Asked as soon as it is back.
            if not lit(record):
                self._failing(record, UNREACHABLE)
                record["next"] = 0
            return
        if lit(record):
            record["spans"][-1][1] = seconds
            record["hand"] = True
            return
        if record["tries"] and not now:
            self._failing(record, NO_ANSWER)
            if seconds < record["next"]:
                return
        record["next"] = seconds + RETRY[min(record["tries"], len(RETRY) - 1)]
        record["tries"] += 1
        if light not in self.lit:
            self.lit.append(light)
            # At once: after a crash, the light is still the rule's to turn off.
            self.manager.save()
        await self.manager.arbiter.claim(self.id, light)
        self._seen_on(record, seconds)

    def _seen_on(self, record: dict[str, Any], seconds: int) -> bool:
        """The light is on (in dry run, as good as on once asked): noted, and journaled the first time."""
        light = record["light"]
        if not (self.value(light) == "on" or (self.dry_run and light in self.lit)):
            return False
        if lit(record):
            return True
        if light not in self.lit:
            return False
        record["spans"].append([seconds, None])
        record["hand"] = False
        self.log("sim_on", self.friendly(light), "ok")
        return True

    def _failing(self, record: dict[str, Any], reason: str) -> None:
        """A light that did not light: in the journal once per period, not at each try."""
        if record["reason"] is None:
            self.log("sim_failed", f"{self.friendly(record['light'])} · {reason.replace('_', ' ')}", "failed")
        record["reason"] = reason

    async def _release_all(self) -> None:
        for light in list(self.lit):
            await self.manager.arbiter.release(self.id, light)
        self.lit.clear()
        self.evenings.close(*_clock(dt_util.now()))
        self.manager.save()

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
        if self.cfg["mode"] == "learned":
            history = await self._habits(now)
        else:
            history = await self._history(now, self.cfg["days_back"])
        self.plan = {}
        for light in self.cfg["lights"]:
            rand = random.Random(f"{self.id}|{light}|{day}")  # noqa: S311 - not security: stable over a restart
            periods = history.get(light)
            if periods is None:
                periods = self._random_periods(rand)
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

    async def async_test(self) -> None:
        """Test: today's plan, in the journal."""
        await self._make_plan(dt_util.now())
        parts = []
        for light, periods in self.plan.items():
            spans = ", ".join(f"{_hm(a)}–{_hm(b)}" for a, b in periods) or "off"
            parts.append(f"{self.friendly(light)} {spans}")
        self.log("test", f"{self.source}: " + " · ".join(parts), "ok")

    async def async_cancel(self) -> None:
        await self._release_all()
        self.manager.update()

    def current_state(self) -> str:
        if self.lit:
            return ST_ACTIVE
        return ST_ARMED if self.running() else ST_IDLE

    def attributes(self) -> dict[str, Any]:
        return {
            "lights": self.cfg["lights"],
            "lit": sorted(self.lit),
            "failing": self.evenings.failing(_clock(dt_util.now())[0]),
            "source": self.source,
            "mode": self.cfg["mode"],
            "running": self.running(),
            "plan": {
                light: [f"{_hm(a)}–{_hm(b)}" for a, b in periods] for light, periods in self.plan.items() if periods
            },
            # Seconds since midnight, for the Activity tab's timeline.
            "periods": {light: [[round(a), round(b)] for a, b in periods] for light, periods in self.plan.items()},
        }

    def status(self) -> dict[str, Any]:
        """With the evening as it goes and those before, for the panel and the card (not for the sensor)."""
        now = dt_util.now()
        day, seconds = _clock(now)
        away = self.manager.vacation if self.cfg["when"] == "vacation" else self.manager.away()
        return {
            **super().status(),
            "simulation": {
                "day": day,
                "midnight": now.timestamp() - seconds,
                "when": self.cfg["when"],
                "away": bool(away),
                "rooms": {light: self._room(light) for light in self.cfg["lights"]},
                "plan": {light: [[round(a), round(b)] for a, b in self.expected(light)] for light in self.cfg["lights"]}
                if self.plan_day == day
                else {},
                "today": self.evenings.today(day),
                "past": self.evenings.past(day),
            },
        }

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


def _clock(now: datetime) -> tuple[str, int]:
    """The local day, and the seconds of its clock."""
    return now.date().isoformat(), now.hour * 3600 + now.minute * 60 + now.second


def _hm(seconds: float) -> str:
    seconds = int(seconds) % 86400
    return f"{seconds // 3600:02d}:{seconds % 3600 // 60:02d}"
