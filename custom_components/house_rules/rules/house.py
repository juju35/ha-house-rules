"""departure_check (what was left on when everyone left) and presence_sim (lights as if someone were home)."""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime
from typing import Any

from homeassistant.core import CALLBACK_TYPE, Event, HomeAssistant, State, callback
from homeassistant.util import dt as dt_util

from ..const import DEPARTURE_CHECK, PRESENCE_SIM, ST_ACTIVE, ST_ALERT, ST_ARMED, ST_IDLE, ST_WAITING
from .base import UNAVAILABLE, Rule, changed
from .evening import NO_ANSWER, RETRY, UNREACHABLE, Evenings, lit
from .simplan import SimPlan

_LOGGER = logging.getLogger(__name__)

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


class PresenceSim(SimPlan, Rule):
    """While on vacation (or nobody home), within the windows: the lights do what they did `days_back` days ago,
    shifted by up to `jitter` (at random when there is no history)."""

    type = PRESENCE_SIM

    def __init__(self, *args: Any) -> None:
        super().__init__(*args)
        self.clear_plan()
        self._lock = asyncio.Lock()  # The minute's check and a retry asked from the panel never act at once.
        self._stopped = False
        self._cancels = 0  # How many times it was cancelled: a check under way then lights nothing more.
        self._before: dict[str, str] = {}  # What an unavailable light was before.

    @property
    def lit(self) -> list[str]:
        """The lights the simulation turned on, and still its own (persisted: after a restart it still turns them off).
        One already on, or turned on by someone else since, is not in it: it is never turned off."""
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
            elif (record := self.evenings.open(day, light)) and record.get("refused"):
                # Never turned on by the rule: someone did.
                self.lit.remove(light)
            else:
                # Still on from before the restart (or not back yet): the rule's again, turned off when its period ends.
                self.manager.arbiter.adopt(self.id, light)
        self.track(self.cfg["lights"], self._on_light)
        self.every(60, self._tick)

    async def async_stop(self) -> None:
        # Not waiting for a check under way, which a slow light may hold: it sees that the rule is gone, and lights
        # nothing more.
        self._stopped = True
        await self._release_all()
        await super().async_stop()

    @callback
    def _on_light(self, event: Event) -> None:
        """A light the simulation turned on, turned on again by someone else: theirs from now on, and left on."""
        old, new = changed(event)
        if old is None or new is None:
            return
        light, ctx = new.entity_id, new.context
        if new.state in UNAVAILABLE:
            if old.state not in UNAVAILABLE:
                self._before[light] = old.state
            return
        # Turned off, lost for a moment, then on: turned on again all the same.
        was = self._before.pop(light, None) if old.state in UNAVAILABLE else old.state
        if was != "off" or new.state != "on" or light not in self.lit:
            return
        if self.manager.ours(ctx):
            return
        record = self.evenings.open(_clock(dt_util.now())[0], light)
        # Nobody behind the change: the light's own report of what it was asked, which may come late.
        alone = ctx.user_id is None and ctx.parent_id is None
        if alone and (self.manager.acted_recently(light) or (record is not None and _answers(record, new))):
            return
        self.lit.remove(light)
        self.manager.arbiter.drop(self.id, light)
        if record is not None:
            record["hand"] = True
        self.manager.save()
        self.manager.update()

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
        cancels = self._cancels
        now = dt_util.now()
        day, seconds = _clock(now)
        if self.plan_day != day and self.enabled:
            # Today's plan, once a day, running or not: the Activity tab shows it.
            await self._make_plan(now)
        if self._stopped:
            return
        self.evenings.turn(day)
        if not self.running():
            if self.lit:
                await self._release_all()
                self.log("stopped", "", "ok")
            else:
                self.evenings.close(day, seconds)
            return
        for light in self.cfg["lights"]:
            if self._stopped:
                return
            if self._cancels != cancels or not self.running():
                # Cancelled, paused, or someone came home while a light was answering: no other one is lit, and the
                # next check turns off those that are.
                break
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
        again at a slower and slower pace (`now`: at once); one turned off, or on again, by hand is left alone."""
        light = record["light"]
        state = self.value(light)
        if record["hand"] and lit(record) and state == "off":
            record["spans"][-1][1] = seconds
        if self._seen_on(record, seconds) or record["hand"]:
            return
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
        if state == "on" and not self.manager.arbiter.lit_by_rule(light):
            # Already on, not from a rule: it plays its part, and stays on afterwards.
            record["spans"].append([seconds, None])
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
        asked = await self.manager.arbiter.claim(self.id, light)
        if self._stopped or (light not in self.lit and not record["hand"]):
            # The rule went (or was cancelled) while the light was answering: it was still off when given back, and
            # nothing else would turn it off.
            if asked and not self.dry_run and not record["hand"] and not self.manager.arbiter.wanted(light):
                await self.manager.call("light", "turn_off", {"entity_id": light})
            return
        # Refused (the service failed): the light is not the rule's if it comes on later.
        record["refused"] = not asked and self.value(light) != "on"
        self._seen_on(record, seconds)

    def _seen_on(self, record: dict[str, Any], seconds: int) -> bool:
        """The light is on (in dry run, as good as on once asked): noted, and journaled the first time."""
        light = record["light"]
        if not (self.value(light) == "on" or (self.dry_run and light in self.lit)):
            return False
        if lit(record):
            return True
        if light not in self.lit:
            if record["hand"]:
                record["spans"].append([seconds, None])
            return record["hand"]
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

    async def async_test(self) -> None:
        """Test: today's plan, in the journal."""
        await self._make_plan(dt_util.now())
        parts = []
        for light, periods in self.plan.items():
            spans = ", ".join(f"{_hm(a)}–{_hm(b)}" for a, b in periods) or "off"
            parts.append(f"{self.friendly(light)} {spans}")
        self.log("test", f"{self.source}: " + " · ".join(parts), "ok")

    async def async_cancel(self) -> None:
        self._cancels += 1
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


def _answers(record: dict[str, Any], state: State) -> bool:
    """`state` is the light's answer to being asked on: the first one, not refused. The minute's check may have seen
    it just before its event came."""
    if not record["tries"] or record.get("refused"):
        return False
    came = _clock(dt_util.as_local(state.last_changed))[1]
    return not record["spans"] or (len(record["spans"]) == 1 and record["spans"][0][0] >= came)


def _clock(now: datetime) -> tuple[str, int]:
    """The local day, and the seconds of its clock."""
    return now.date().isoformat(), now.hour * 3600 + now.minute * 60 + now.second


def _hm(seconds: float) -> str:
    seconds = int(seconds) % 86400
    return f"{seconds // 3600:02d}:{seconds % 3600 // 60:02d}"
